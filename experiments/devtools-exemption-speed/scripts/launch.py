#!/usr/bin/env python3
"""Start night.sh once as a launchd job (not exempt, no restart, gone after reboot)."""
import os, plistlib, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
label = "local.xprotect-bench"
plist = f"{here}/{label}.plist"
with open(plist, "wb") as f:
    plistlib.dump({"Label": label, "ProgramArguments": ["/bin/bash", f"{here}/night.sh", *sys.argv[1:]],
                   "RunAtLoad": True, "StandardErrorPath": f"{here}/launchd.err",
                   "ProcessType": "Interactive"}, f)
domain = f"gui/{os.getuid()}"
subprocess.run(["launchctl", "bootout", f"{domain}/{label}"], capture_output=True)
subprocess.run(["launchctl", "bootstrap", domain, plist], check=True)
