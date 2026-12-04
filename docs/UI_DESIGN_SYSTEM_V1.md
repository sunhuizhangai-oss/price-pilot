# PricePilot UI Design System V1.0

## Design direction
- Visual language: Stripe-inspired professional fintech + AI Copilot.
- Density: bright, calm, generous whitespace; suitable for small-business owners.
- Desktop layout: fixed left navigation, central workspace, contextual right AI assistant / decision panel.
- Mobile: compact bottom navigation and stacked workspace.

## Tokens
- Brand green: #174C37
- Action green: #216448
- Soft green: #EAF2EC
- Main background: #F7F9F7
- Surface: #FFFFFF
- Main text: #1F2B24
- Secondary text: #718078
- Border: #E6EBE6
- Warning: #A86D19 on #FFF6E8
- Danger: #B54842

Typography: Inter with system Chinese sans-serif fallback. Use consistent numeric alignment for prices and metrics. Avoid decorative gradients and excessive shadows.

## Core components
- Fixed sidebar navigation
- Sticky top bar and connection status
- Page heading with eyebrow, title, subtitle and primary action
- KPI cards with explicit data scope
- Empty states for unconnected modules
- AI conversation bubbles and message composer
- Product fact panel with unknown-field handling
- Decision callout, scenario rows and risk tags
- Primary, secondary and ghost buttons

## Three core pages in V1
1. Business Overview: only displays data from current active session; absent real merchant history is shown as empty/—, never fabricated.
2. Product Management: displays current session product facts and explicitly labels the record as session-level, not a durable product master.
3. Intelligent Pricing: preserves the existing /api/agent/message interaction and decision engine calls, with product facts and decision report in the right contextual panel.

Other navigation destinations (sales analytics, market monitoring, risk monitoring, business review) currently show honest not-connected/not-implemented states; they are not represented as completed functionality.

## Integration and safety
- Existing /api/agent/message contract is unchanged.
- Existing Python pricing simulation and risk screening remain the source of computed outputs.
- No real prices are automatically changed.
- Simulated demand parameters must remain visibly identified as assumptions.
- UI does not fabricate sales, profit, competitor quotes or user counts.