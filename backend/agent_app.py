"""Standalone PricePilot Agent MVP. Run: python -m backend.agent_app"""
from __future__ import annotations
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from backend.agent_orchestrator import handle_message

ROOT=Path(__file__).resolve().parent.parent
HTML=ROOT/"frontend"/"agent.html"

class Handler(BaseHTTPRequestHandler):
    def send_json(self,status,data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)));self.send_header("Cache-Control","no-store")
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path=="/favicon.ico":
            self.send_response(204);self.end_headers();return
        if path=="/api/health":
            return self.send_json(200,{"ok":True,"version":"0.3-alpha","mode":"deterministic-agent-with-simulated-demand"})
        if path in ("/","/index.html"):path="/agent.html"
        if path=="/agent.html":
            try:raw=HTML.read_bytes()
            except FileNotFoundError:return self.send_json(500,{"error":"frontend/agent.html not found"})
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw);return
        return self.send_json(404,{"error":"Not found"})
    def do_POST(self):
        if urlsplit(self.path).path!="/api/agent/message":return self.send_json(404,{"error":"Not found"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<=0 or size>64*1024:raise ValueError("请求为空或超过64KB")
            p=json.loads(self.rfile.read(size))
            result=handle_message(p.get("session_id"),p.get("message",""),p.get("action","message"),p.get("extra"))
            return self.send_json(200,result)
        except Exception as exc:return self.send_json(400,{"error":str(exc)})
    def log_message(self,fmt,*args):print("[PricePilot Agent]",fmt%args)

def main():
    server=ThreadingHTTPServer(("127.0.0.1",8770),Handler)
    print("PricePilot Agent V0.3-alpha running at http://127.0.0.1:8770")
    print("Mode: local orchestration; demand inputs in this MVP are explicitly simulated.")
    server.serve_forever()

if __name__=="__main__":main()
