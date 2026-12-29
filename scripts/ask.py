#!/usr/bin/env python3
import http.client
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request


def main():
    token = os.environ.get("RHOAI_MCP_TOKEN")
    if not token:
        try:
            token = subprocess.check_output(["oc", "whoami", "-t"], text=True).strip()
        except (OSError, subprocess.CalledProcessError):
            sys.exit("Log in with oc login, or export RHOAI_MCP_TOKEN.")
    if not token.strip():
        sys.exit("The OpenShift token is empty.")
    question = " ".join(sys.argv[1:]) or os.environ.get(
        "QUESTION", "Which data science projects are available on my cluster?"
    )
    headers = {"Content-Type": "application/json", "X-LCS-Merge-Server-Tools": "true"}
    if os.environ.get("LCORE_AUTH_MODULE") == "k8s":
        headers["Authorization"] = "Bearer " + token
    else:
        headers["MCP-HEADERS"] = json.dumps({"rhoai-mcp": {"Authorization": "Bearer " + token}})
    request = urllib.request.Request(
        os.environ.get("LCORE_URL", "http://127.0.0.1:8080").rstrip("/") + "/v1/responses",
        data=json.dumps({"model": "openai/rits/zai-org/glm-5-3", "input": question}).encode(),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            result = json.load(response)
        print(json.dumps(result, indent=2))
        failed = [item for item in result.get("output", []) if item.get("status") == "failed"]
        if result.get("error") or result.get("status") in ("failed", "incomplete") or failed:
            sys.exit("LCore returned an error, incomplete response, or failed tool call; inspect the JSON above.")
    except urllib.error.HTTPError as error:
        print(f"LCore HTTP {error.code}: {error.read().decode()}", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException) as error:
        sys.exit(f"LCore request failed: {error}")


if __name__ == "__main__":
    main()
