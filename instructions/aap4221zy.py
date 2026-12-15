#!/usr/bin/env python3
"""
aap4221zy.py — AAP4221ZY one-click root enabler
config backup, decrypts it, patches UserLevel/SSH/Telnet, re-encrypts it,
and uploads it back — no manual cookie copy-paste needed.

Setup (one time):
    pip install playwright
    playwright install chromium

Usage:
    python3 aap4221zy.py --host 192.168.1.1 --password "your_admin_password"
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

KEY = "eqceIcM3cBmbUnysiUw4uG4aVaPE31mh"


def openssl(mode: str, infile: Path, outfile: Path):
    cmd = [
        "openssl", "aes-256-cbc", "-md", "MD5", "-k", KEY,
        "-d" if mode == "d" else "-e",
        "-in", str(infile), "-out", str(outfile),
    ]
    subprocess.run(cmd, check=True)


def patch_xml(path: Path):
    xml = path.read_text(encoding="utf-8")

    xml = re.sub(
        r'(<UserLevel PARAMETER="configured" TYPE="uint8" MAX="2" MIN="0">)\d+(</UserLevel>)',
        r"\g<1>0\g<2>", xml,
    )

    def patch_block(block: str) -> str:
        block = re.sub(
            r'(<Type PARAMETER="configured" TYPE="string" LENGTH="64">)[^<]*(</Type>)',
            r"\g<1>all\g<2>", block, count=1,
        )
        if "<Interface" in block:
            block = re.sub(
                r'(<Interface PARAMETER="configured" TYPE="string" LENGTH="64">)[^<]*(</Interface>)',
                r"\g<1>LAN\g<2>", block, count=1,
            )
        else:
            block = block.replace(
                "</Type>",
                '</Type>\n      <Interface PARAMETER="configured" TYPE="string" LENGTH="64">LAN</Interface>',
                1,
            )
        return block

    xml = re.sub(r"<SSH>.*?</SSH>", lambda m: patch_block(m.group(0)), xml, flags=re.S, count=1)
    xml = re.sub(r"<TELNET>.*?</TELNET>", lambda m: patch_block(m.group(0)), xml, flags=re.S, count=1)

    path.write_text(xml, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="192.168.1.1")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", required=True)
    ap.add_argument("--workdir", default=".")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright not installed. Run: pip install playwright && playwright install chromium")

    workdir = Path(args.workdir)
    cfg = workdir / "config.cfg"
    xml = workdir / "config.xml"
    out = workdir / "config_modified.cfg"
    base = f"https://{args.host}"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--ignore-certificate-errors"])
        ctx = browser.new_context(ignore_https_errors=True, accept_downloads=True)
        page = ctx.new_page()

        print(f"[1/5] Logging into {base} ...")
        page.goto(base, wait_until="networkidle")
        try:
            page.fill('input[name="username"]:visible, input#username:visible, input[type="text"]:visible', args.user)
        except Exception:
            pass
        page.fill('input[type="password"]:visible, input#password:visible', args.password)
        page.keyboard.press("Enter")
        page.wait_for_load_state("networkidle")
        time.sleep(3)
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            pass
        print(f"      post-login URL: {page.url}")
        print(f"      post-login title: {page.title()!r}")

        print("[2/5] Downloading config backup ...")
        try:
            trig = ctx.request.post(
                f"{base}/cgi-bin/backupRestore.cgi",
                form={"configFilter": "1"},
            )
            print(f"      trigger POST status: {trig.status}")
            full_body = trig.text()
            print(f"      trigger POST FULL body:\n--- BEGIN ---\n{full_body}\n--- END ---")
        except Exception as e:
            print(f"      trigger POST raised: {e}")

        resp = None
        for attempt in range(1, 6):
            time.sleep(2)
            resp = ctx.request.get(f"{base}/romfile.cfg")
            print(f"      attempt {attempt}: GET /romfile.cfg -> HTTP {resp.status}")
            if resp.ok:
                break
        if resp is None or not resp.ok:
            # Dump current cookies and the login page content for debugging
            cookies = ctx.cookies()
            print(f"      current cookies: {cookies}")
            sys.exit(
                f"Failed to fetch /romfile.cfg after retries (last HTTP {resp.status if resp else 'N/A'}). "
                f"Login may not have succeeded, or the file path/params differ on this firmware."
            )
        cfg.write_bytes(resp.body())
        print(f"      saved {cfg}")

        print("[3/5] Decrypting + patching ...")
        openssl("d", cfg, xml)
        patch_xml(xml)
        openssl("e", xml, out)
        print(f"      wrote {out}")

        print("[4/5] Uploading modified config ...")
        try:
            ctx.request.post(
                f"{base}/cgi-bin/backupRestore.cgi",
                multipart={
                    "tools_FW_UploadFile": {
                        "name": out.name,
                        "mimeType": "application/octet-stream",
                        "buffer": out.read_bytes(),
                    },
                    "restoreFlag": "2",
                    "postflag": "1",
                    "HTML_HEADER_TYPE": "1",
                    "act": "1",
                },
            )
        except Exception as e:
            # router often drops the connection immediately as it starts rebooting
            print(f"      (request ended with: {e} — normal if the router rebooted immediately)")
        print("[5/5] Upload sent, router should reboot (~2 min).")
        browser.close()

    print()
    print(f"Done. Wait ~2 min then:")
    print(f"  ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa {args.user}@{args.host}")


if __name__ == "__main__":
    main()
