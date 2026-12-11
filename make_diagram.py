"""Draw the Module 12 architecture diagram."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "diagram.png"
W, H = 1600, 1080

FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def font(size: int, bold: bool = False):
    path = BOLD if bold else FONT
    return ImageFont.truetype(path, size)


def wrap(draw: ImageDraw.ImageDraw, text: str, face, width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            trial = f"{current} {word}"
            if draw.textlength(trial, font=face) <= width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def main() -> None:
    image = Image.new("RGB", (W, H), "#f4f1ea")
    draw = ImageDraw.Draw(image)
    title = font(28, True)
    head = font(18, True)
    body = font(15)
    small = font(13)

    draw.text((40, 24), "MCP host for a development-team assistant", font=title, fill="#1c1915")
    draw.text(
        (40, 62),
        "One host. One client per server. Remote SaaS uses HTTP+SSE. The repo stays on stdio.",
        font=body,
        fill="#4a453e",
    )

    draw.rounded_rectangle((30, 100, 1570, 430), radius=18, fill="#e7f0ea", outline="#1f6b45", width=3)
    draw.text((48, 112), "HOST  —  IDE agent process (Claude Code or a LangGraph app)", font=head, fill="#1f6b45")
    draw.text(
        (48, 140),
        "The host owns the conversation. It does not talk to GitHub, Jira, Slack, or the disk except through a client.",
        font=small,
        fill="#24553a",
    )

    clients = [
        (48, "Client: GitHub", "Spawned by the host.\nSpeaks MCP to one server.\nNo other server."),
        (424, "Client: Jira", "Own session and own\ncapability list.\nCreate-ticket calls only."),
        (800, "Client: Slack", "Own session.\nSend-message calls only.\nNo file or ticket tools."),
        (1176, "Client: codebase", "Spawned as a local\nsubprocess of the host.\nDies with the host."),
    ]
    for x, label, text in clients:
        draw.rounded_rectangle((x, 180, x + 340, 400), radius=14, fill="#ffffff", outline="#1f6b45", width=2)
        draw.text((x + 16, 196), label, font=head, fill="#1c1915")
        y = 232
        for line in wrap(draw, text, body, 308):
            draw.text((x + 16, y), line, font=body, fill="#3c3832")
            y += 24

    servers = [
        (
            48,
            "#f4e2c4",
            "#8a5a12",
            "SERVER  GitHub",
            "Transport: HTTP + SSE\nWhy: issues live in GitHub's cloud. The server is shared and long-lived, so it cannot be a stdin child of one laptop.\nTools: list_issues, get_issue\nResources: issue://{n}\nPrompts: triage_bug",
        ),
        (
            424,
            "#f4e2c4",
            "#8a5a12",
            "SERVER  Jira",
            "Transport: HTTP + SSE\nWhy: tickets are created in a remote Jira site. SSE keeps one MCP session open while the host is elsewhere.\nTools: create_ticket\nResources: project://{key}\nPrompts: bug_report",
        ),
        (
            800,
            "#f4e2c4",
            "#8a5a12",
            "SERVER  Slack",
            "Transport: HTTP + SSE\nWhy: messages go to a remote workspace. A stdio process on one machine would not be reachable by the rest of the team.\nTools: post_message\nResources: channel://{id}\nPrompts: incident_update",
        ),
        (
            1176,
            "#d9e6f5",
            "#1d4e89",
            "SERVER  local codebase",
            "Transport: stdio\nWhy: the files are on this machine. The host spawns the server and pipes JSON-RPC. No listening port.\nTools: read_file, search_code\nResources: file://{path}\nPrompts: explain_file",
        ),
    ]
    for x, fill, ink, label, text in servers:
        draw.rounded_rectangle((x, 520, x + 340, 900), radius=14, fill=fill, outline=ink, width=2)
        draw.text((x + 16, 536), label, font=head, fill=ink)
        y = 572
        for line in wrap(draw, text, small, 308):
            draw.text((x + 16, y), line, font=small, fill="#1c1915")
            y += 20
        # arrow from the client down to its server
        cx = x + 170
        draw.line((cx, 400, cx, 520), fill=ink, width=3)
        draw.polygon([(cx - 7, 508), (cx + 7, 508), (cx, 522)], fill=ink)

    draw.text((40, 930), "Orange servers are remote. The blue server is local.", font=body, fill="#4a453e")
    draw.text(
        (40, 962),
        "Primitives: Tools do the action, Resources are readable data, Prompts are reusable task templates.",
        font=body,
        fill="#4a453e",
    )
    draw.text(
        (40, 1004),
        "A client is paired with one server. The host is the only place that sees all four results together.",
        font=body,
        fill="#4a453e",
    )
    image.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
