"""Runs JavaScript for the tests: with Node if it is installed, otherwise with macOS's own jsc."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"


def run(source: str, call: str) -> object:
    """Run `source`, then return the value of the expression `call`.

    The program goes into a temporary file, because Linux refuses a single
    argument longer than 128 KB.
    """
    if shutil.which("node"):
        program, show = shutil.which("node"), "console.log"
    elif os.path.exists(JSC):
        program, show = JSC, "print"
    else:
        raise unittest.SkipTest("Needs Node or macOS's jsc to run JavaScript, and neither is installed.")

    handle, name = tempfile.mkstemp(prefix="engine-", suffix=".js", dir=str(Path(__file__).resolve().parent))
    try:
        with open(handle, "w", encoding="utf-8") as file:
            file.write("%s\n%s(JSON.stringify((%s)));\n" % (source, show, call))
        done = subprocess.run([program, name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    finally:
        os.remove(name)
    if done.returncode != 0:
        raise RuntimeError("The JavaScript stopped with an error:\n%s" %
                           (done.stdout + done.stderr).decode("utf-8", "replace")[-2000:])
    return json.loads(done.stdout.decode("utf-8"))
