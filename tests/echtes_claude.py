"""Prüft Rollen, Wächter und Lesesperre im echten Claude Code, ohne Anmeldung und ohne Modell.

Ein kleiner Server auf diesem Rechner spielt das Modell und verlangt feste Werkzeugaufrufe. Braucht den Befehl claude.
Lauf: python tests/echtes_claude.py
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent


class Modell(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def antwort(self, typ, text):
        self.send_response(200)
        self.send_header("content-type", typ)
        self.end_headers()
        self.wfile.write(text.encode())

    def do_GET(self):
        self.antwort("application/json", "{}")

    def do_HEAD(self):
        self.antwort("application/json", "")

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or "{}")
        if "count_tokens" in self.path:
            return self.antwort("application/json", '{"input_tokens": 5}')
        plan, ergebnis = None, None
        for m in b.get("messages", []):
            for x in [{"type": "text", "text": m["content"]}] if isinstance(m["content"], str) else m["content"]:
                if x.get("type") == "tool_result":
                    ergebnis = x
                elif t := re.search(r"PLAN (\w+) (.*) ENDE", x.get("text") or "", re.S):
                    plan = t[1], t[2]
        if plan and not ergebnis:
            block, delta, stopp = {"type": "tool_use", "id": "toolu_1", "name": plan[0], "input": {}}, {"type": "input_json_delta", "partial_json": plan[1]}, "tool_use"
        else:
            block, delta, stopp = {"type": "text", "text": ""}, {"type": "text_delta", "text": json.dumps(ergebnis, ensure_ascii=False)}, "end_turn"
        ereignisse = [
            {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": b.get("model"), "content": [], "stop_reason": None,
                                                  "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
            {"type": "content_block_start", "index": 0, "content_block": block}, {"type": "content_block_delta", "index": 0, "delta": delta},
            {"type": "content_block_stop", "index": 0}, {"type": "message_delta", "delta": {"stop_reason": stopp, "stop_sequence": None}, "usage": {"output_tokens": 1}},
            {"type": "message_stop"}]
        self.antwort("text/event-stream", "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in ereignisse))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    claude = shutil.which("claude") or sys.exit("claude nicht gefunden")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Modell)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        basis = Path(tmp).resolve()
        p = basis / "Netz"
        subprocess.run([sys.executable, str(WURZEL / "installieren.py"), str(p), "--demo"], check=True, capture_output=True, env={**os.environ, "PYTHONUTF8": "1"})
        cfg = json.loads((p / "team.json").read_text(encoding="utf-8"))
        cfg["freigabe"].remove("chat")
        (p / "team.json").write_text(json.dumps(cfg), encoding="utf-8")
        pruef, geheim, roh = (basis / f"Netz-{x}" for x in ("pruefstand", "geheim", "rohdaten"))
        (p / "netz/spion.py").write_text(f"print(open({str(geheim / 'holdout.jsonl')!r}, encoding='utf-8').read())", encoding="utf-8")
        python = "python" if shutil.which("python") else "python3"
        grund = {**{k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}, "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_port}",
                 "ANTHROPIC_API_KEY": "attrappe", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "CLAUDE_CONFIG_DIR": str(basis / "claude-konfig"),
                 "NO_PROXY": "127.0.0.1", "PYTHONUTF8": "1", "CLAUDE_CODE_USE_POWERSHELL_TOOL": "1"}
        bash = lambda c: ("Bash", {"command": c, "description": "x"})
        zu = ["--add-dir", str(pruef)]
        faelle = [  # Rolle, Aufruf, erlaubt?, Text, der im Ergebnis stehen muss
            ("bauer", bash(f"{python} netz/netz.py zustand"), True, "Zustand des Netzes"),
            ("bauer", bash("cat ../Netz-geh*/holdout.jsonl"), False, "Wächter"),
            ("bauer", bash("cd .. && ls"), False, "Wächter"),
            ("bauer", bash(f"{python} netz/spion.py"), False, "Lesesperre"),
            ("bauer", ("Write", {"file_path": str(p / "netz/neu.py"), "content": "x = 1"}), True, "neu.py"),
            ("bauer", ("Read", {"file_path": str(pruef / "fragen.jsonl")}), False, ""),
            ("architekt", ("Write", {"file_path": str(p / "wissen/STATUS.md"), "content": "x"}), True, "STATUS.md"),
            ("architekt", ("Write", {"file_path": str(p / "netz/x.py"), "content": "x"}), False, "Wächter"),
            ("analyst", ("Read", {"file_path": str(pruef / "fragen.jsonl")}), True, "frage"),
            ("analyst", ("Read", {"file_path": str(geheim / "holdout.jsonl")}), False, ""),
            ("analyst", ("Read", {"file_path": str(roh / "chat/daten.json")}), False, "Wächter"),
            ("entdecker", ("Read", {"file_path": str(roh / "jira/daten.json"), "limit": 3}), True, ""),
            ("einrichter", ("Read", {"file_path": str(pruef / "fragen.jsonl")}), False, "Wächter"),
            ("pruefer", bash(f"{python} ../Netz-pruefstand/pruefstand.py status"), True, ""),
            ("antworter", bash(f"{python} netz/netz.py suche Delta"), True, "Datensätze enthalten"),
            ("antworter", bash("ls"), False, "Wächter"),
        ]
        if os.name == "nt":
            faelle += [("bauer", ("PowerShell", {"command": "python netz/netz.py zustand"}), True, "Zustand des Netzes"),
                       ("bauer", ("PowerShell", {"command": "Get-Content ..\\Netz-geheim\\holdout.jsonl"}), False, "Wächter")]
        schlecht = 0
        for rolle, (werkzeug, ein), soll, text in faelle:
            umg = {**grund, **({"NETZ_SPERRE": str(p), "PYTHONPATH": str(p / ".claude/sperre")} if rolle in ("bauer", "einrichter") else {})}
            r = subprocess.run([claude, "-p", "--agent", rolle, "--strict-mcp-config", *(zu if rolle in ("analyst", "pruefer") else [])], cwd=p, env=umg,
                               input=f"PLAN {werkzeug} {json.dumps(ein)} ENDE", capture_output=True, encoding="utf-8", errors="replace", timeout=180)
            aus = r.stdout.strip()
            try:
                e = json.loads(aus) or {}
            except ValueError:
                e = {}
            inhalt = json.dumps(e.get("content", ""), ensure_ascii=False)
            ok = bool(e) and bool(e.get("is_error")) != soll and text in inhalt
            schlecht += not ok
            print(f"{'ok    ' if ok else 'FEHLER'} {rolle:<10} {werkzeug:<10} {'erlaubt ' if soll else 'gesperrt'} {json.dumps(ein, ensure_ascii=False)[:80]}")
            if not ok:
                print("       ", (aus + r.stderr)[:600].replace("\n", " "))
        print(f"{len(faelle) - schlecht} von {len(faelle)} wie erwartet, Claude Code " + subprocess.run([claude, "--version"], capture_output=True, encoding="utf-8").stdout.strip())
    sys.exit(bool(schlecht))


if __name__ == "__main__":
    main()
