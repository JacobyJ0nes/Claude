"""Sends the daily summary email via Gmail SMTP."""
import smtplib
from email.mime.text import MIMEText

from .config import Config
from .ranking import MemberSim


def build_summary(top_members: list[MemberSim], rebalance_result: dict, alpaca) -> str:
    lines = ["Congress Trading Mirror - Daily Summary", "=" * 40, ""]

    lines.append(f"Top {len(top_members)} performers (trailing 12 months, simulated):")
    for rank, member in enumerate(top_members, start=1):
        ret = member.total_return_pct(alpaca)
        lines.append(
            f"  {rank}. {member.representative} ({member.party or '?'}, {member.chamber or '?'}) "
            f"- {ret:+.1f}% over {member.trade_count} trades"
        )

    lines.append("")
    lines.append(f"Account equity before rebalance: ${rebalance_result['equity_before']:,.2f}")

    lines.append("")
    lines.append("Previous positions (liquidated):")
    if rebalance_result["previous_positions"]:
        for symbol, value in rebalance_result["previous_positions"].items():
            lines.append(f"  {symbol}: ${value:,.2f}")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("New target positions:")
    for symbol, notional in rebalance_result["orders_placed"].items():
        lines.append(f"  {symbol}: ${notional:,.2f}")

    return "\n".join(lines)


def send_email(config: Config, subject: str, body: str):
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = config.GMAIL_ADDRESS
    msg["To"] = config.EMAIL_TO

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
        server.send_message(msg)
