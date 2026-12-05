"""Small randomized price-intent experiment for PricePilot.

The experiment randomizes one candidate price per respondent. Responses are stated
purchase intentions, not transactions or causal demand estimates.
"""
from __future__ import annotations
import json, math, random, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent.parent / "private" / "wtp_experiments.sqlite3"

def _now():
    return datetime.now(timezone.utc).isoformat()

def _connect(db_path=None):
    path=Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    c=sqlite3.connect(path)
    c.row_factory=sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS experiments(
      experiment_id TEXT PRIMARY KEY, product_json TEXT NOT NULL,
      prices_json TEXT NOT NULL, created_at TEXT NOT NULL, status TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS assignments(
      respondent_id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL,
      assigned_price REAL NOT NULL, created_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS responses(
      response_id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL,
      respondent_id TEXT NOT NULL, assigned_price REAL NOT NULL,
      would_buy INTEGER NOT NULL, segment_label TEXT NOT NULL,
      submitted_at TEXT NOT NULL,
      UNIQUE(experiment_id, respondent_id),
      FOREIGN KEY(experiment_id) REFERENCES experiments(experiment_id))""")
    return c

def suggest_test_prices(unit_cost: float, other_variable_cost: float=0.0, fee_rate: float=0.0,
                        market_reference: float|None=None, current_price: float|None=None) -> dict:
    values=[float(unit_cost),float(other_variable_cost),float(fee_rate)]
    if any(not math.isfinite(x) or x<0 for x in values) or fee_rate>=1:
        raise ValueError("成本和费率不合法")
    floor=(unit_cost+other_variable_cost)/(1-fee_rate)
    anchors=[float(x) for x in (market_reference,current_price) if x is not None and math.isfinite(float(x)) and float(x)>0]
    anchor=max([floor]+anchors)
    raw=[max(floor,anchor*0.9),max(floor,anchor),max(floor,anchor*1.1)]
    prices=sorted({round(x) for x in raw})
    if len(prices)<3:
        prices=[round(floor),round(floor*1.08),round(floor*1.16)]
    return {"price_floor":round(floor,2),"candidate_prices":prices,
      "anchor_basis":"同款市场参考价/当前售价与成本底线共同确定" if anchors else "成本底线推导的探索性价格",
      "notice":"这是调查候选价的初始建议，不是模型认定的最优价格；店主可修改，并应避免低于成本底线。"}

def create_experiment(product: dict, prices: list, db_path=None) -> dict:
    name=str((product or {}).get("name","")).strip()
    if not name: raise ValueError("商品名称不能为空")
    clean=sorted({round(float(p),2) for p in prices})
    if len(clean)!=3 or any(not math.isfinite(p) or p<=0 for p in clean):
        raise ValueError("请提供三个不同且大于0的测试价格")
    eid=uuid.uuid4().hex[:12]
    with _connect(db_path) as c:
        c.execute("INSERT INTO experiments VALUES(?,?,?,?,?)",
          (eid,json.dumps(product,ensure_ascii=False),json.dumps(clean),_now(),"open"))
    return {"experiment_id":eid,"product":product,"prices":clean,
      "survey_url":"/survey?experiment_id="+eid,
      "design":"随机分配：每位顾客只看到一个价格；回答是否愿意购买。",
      "evidence_label":"stated_preference_experiment",
      "notice":"调查购买意愿不等于真实成交；请尽量让不同价格组的顾客来源和调查时段可比。"}

def assign_price(experiment_id: str, db_path=None) -> dict:
    with _connect(db_path) as c:
        exp=c.execute("SELECT * FROM experiments WHERE experiment_id=?",(experiment_id,)).fetchone()
        if not exp or exp["status"]!="open": raise ValueError("调查不存在或已关闭")
        prices=json.loads(exp["prices_json"])
        counts={p:c.execute("SELECT COUNT(*) FROM responses WHERE experiment_id=? AND assigned_price=?",
                            (experiment_id,p)).fetchone()[0] for p in prices}
    minimum=min(counts.values())
    candidates=[p for p,n in counts.items() if n==minimum]
    price=random.choice(candidates)
    respondent_id=uuid.uuid4().hex
    with _connect(db_path) as c:
        c.execute("INSERT INTO assignments VALUES(?,?,?,?,0)",(respondent_id,experiment_id,price,_now()))
    return {"experiment_id":experiment_id,"respondent_id":respondent_id,"assigned_price":price,
            "product":json.loads(exp["product_json"]),
            "assignment_method":"随机分配至当前样本较少的价格组（近似均衡）"}

def submit_response(experiment_id: str, respondent_id: str, assigned_price: float,
                    would_buy: bool, segment_label: str="未分类", db_path=None) -> dict:
    rid=str(respondent_id).strip()
    if not rid: raise ValueError("缺少本次匿名答题编号")
    if not isinstance(would_buy,bool): raise ValueError("购买意愿必须为是/否")
    with _connect(db_path) as c:
        exp=c.execute("SELECT * FROM experiments WHERE experiment_id=?",(experiment_id,)).fetchone()
        if not exp or exp["status"]!="open": raise ValueError("调查不存在或已关闭")
        prices=json.loads(exp["prices_json"])
        p=round(float(assigned_price),2)
        assignment=c.execute("SELECT assigned_price,used FROM assignments WHERE respondent_id=? AND experiment_id=?",
                             (rid,experiment_id)).fetchone()
        if not assignment or assignment["used"] or abs(float(assignment["assigned_price"])-p)>1e-9:
            raise ValueError("调查分组凭证无效或已使用，请重新打开调查链接")
        if p not in prices: raise ValueError("该价格不属于本次调查")
        try:
            c.execute("INSERT INTO responses VALUES(?,?,?,?,?,?,?)",
              (uuid.uuid4().hex,experiment_id,rid,p,int(would_buy),str(segment_label)[:40],_now()))
            c.execute("UPDATE assignments SET used=1 WHERE respondent_id=?",(rid,))
        except sqlite3.IntegrityError:
            raise ValueError("本次答题已提交，不能重复计入")
    return {"saved":True,"message":"感谢参与，回答已记录。"}

def _wilson(successes: int, n: int, z: float=1.96):
    if n<=0:return None
    phat=successes/n; den=1+z*z/n
    center=(phat+z*z/(2*n))/den
    half=z*math.sqrt(phat*(1-phat)/n+z*z/(4*n*n))/den
    return [max(0,center-half),min(1,center+half)]

def analyze_experiment(experiment_id: str, owner_adjustment: float=0.0, reachable_customers: float|None=None,
                       db_path=None) -> dict:
    adjustment=float(owner_adjustment)
    if not math.isfinite(adjustment) or not -0.5<=adjustment<=0.5:
        raise ValueError("店主经验调整幅度须在 -50% 至 +50% 之间")
    with _connect(db_path) as c:
        exp=c.execute("SELECT * FROM experiments WHERE experiment_id=?",(experiment_id,)).fetchone()
        if not exp: raise ValueError("调查不存在")
        prices=json.loads(exp["prices_json"])
        rows=c.execute("SELECT assigned_price, would_buy, segment_label FROM responses WHERE experiment_id=?",
                       (experiment_id,)).fetchall()
    summary=[]
    for p in prices:
        group=[r for r in rows if r["assigned_price"]==p]
        n=len(group); yes=sum(r["would_buy"] for r in group)
        rate=yes/n if n else None
        adjusted=min(1,max(0,rate+adjustment)) if rate is not None else None
        summary.append({"price":p,"respondents":n,"would_buy":yes,"would_not_buy":n-yes,
          "stated_intent_rate":rate,"wilson_95_ci":_wilson(yes,n),
          "owner_adjusted_intent_rate":adjusted,
          "owner_adjustment":adjustment if n else None,
          "estimated_intenders_at_reach":adjusted*float(reachable_customers) if adjusted is not None and reachable_customers is not None else None})
    tasks=[]
    for i,r in enumerate(rows):
        tasks.append({"segment_id":r["segment_label"] or "未分类",
          "alternatives":[{"product_id":"target_product","price":r["assigned_price"]}],
          "chosen_alternative_id":"target_product" if r["would_buy"] else "outside_option",
          "is_simulated":False})
    fit=None
    if len(tasks)>=30 and len({r["assigned_price"] for r in rows})==3 and len({r["would_buy"] for r in rows})==2:
        try:
            from backend.hcmp.estimation import fit_segmented_mnl, estimate_wtp
            fit=fit_segmented_mnl(tasks,[])
        except (ValueError, ArithmeticError):
            fit=None
    return {"experiment_id":experiment_id,"product":json.loads(exp["product_json"]),
      "model":"randomized_single_price_stated_intent_V1",
      "evidence_label":"stated_preference_experiment","is_simulated":False,
      "total_responses":len(rows),"price_groups":summary,"exploratory_hcmp_fit":fit,
      "owner_adjustment":adjustment,
      "limitations":["这是陈述购买意愿，不是实际成交率。",
        "样本较少时区间较宽；价格组客群/时段不平衡会产生偏差。",
        "店主经验调整单独展示，不覆盖原始调查结果。",
        "只有随机分配执行规范、样本来源可比时，才可谨慎解释价格组差异；仍不能直接等同真实市场需求。"]}

def close_experiment(experiment_id: str, db_path=None):
    with _connect(db_path) as c:
        cur=c.execute("UPDATE experiments SET status='closed' WHERE experiment_id=?",(experiment_id,))
        if cur.rowcount==0: raise ValueError("调查不存在")
    return {"experiment_id":experiment_id,"status":"closed"}
