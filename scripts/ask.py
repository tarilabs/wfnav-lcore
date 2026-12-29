#!/usr/bin/env python3
import http.client
import json
import os
import re
import signal
import ssl
import subprocess
import sys
import urllib.error
import urllib.request


def cluster_response(data, headers):
    command = [
        "oc", "-n", "rhoai-wfnav", "port-forward", "--address=127.0.0.1",
        "service/wfnav-lcore", ":8443",
    ]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as tunnel:
        try:
            for line in tunnel.stdout:
                match = re.fullmatch(r"Forwarding from 127\.0\.0\.1:(\d+) -> 8443", line.strip())
                if match:
                    break
            else:
                sys.exit("Failed to start the wfnav-lcore port-forward.")

            # Skip certificate verification only for this loopback tunnel.
            connection = http.client.HTTPSConnection(
                "127.0.0.1", int(match[1]), timeout=300, context=ssl._create_unverified_context()
            )
            try:
                connection.request("POST", "/v1/responses", data, headers)
                with connection.getresponse() as response:
                    if response.status != 200:
                        sys.exit(f"LCore HTTP {response.status}: {response.read().decode()}")
                    return json.load(response)
            finally:
                connection.close()
        finally:
            tunnel.terminate()


def main():
    cluster = sys.argv[1:] == ["--cluster"]
    if cluster:
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    token = None if cluster else os.environ.get("RHOAI_MCP_TOKEN")
    if not token:
        try:
            token = subprocess.check_output(["oc", "whoami", "-t"], text=True).strip()
        except (OSError, subprocess.CalledProcessError):
            sys.exit("Log in with oc login." if cluster else "Log in with oc login, or export RHOAI_MCP_TOKEN.")
    if not token.strip():
        sys.exit("The OpenShift token is empty.")
    question = ("" if cluster else " ".join(sys.argv[1:])) or os.environ.get(
        "QUESTION", "Which data science projects are available on my cluster?"
    )
    headers = {"Content-Type": "application/json", "X-LCS-Merge-Server-Tools": "true"}
    if cluster or os.environ.get("LCORE_AUTH_MODULE") == "k8s":
        headers["Authorization"] = "Bearer " + token
    else:
        headers["MCP-HEADERS"] = json.dumps({"rhoai-mcp": {"Authorization": "Bearer " + token}})
    data = json.dumps({"model": "openai/rits/zai-org/glm-5-3", "input": question}).encode()
    try:
        if cluster:
            result = cluster_response(data, headers)
        else:
            url = os.environ.get("LCORE_URL", "http://127.0.0.1:8080").rstrip("/")
            request = urllib.request.Request(url + "/v1/responses", data=data, headers=headers)
            with urllib.request.urlopen(request, timeout=300) as response:
                result = json.load(response)
        print(json.dumps(result, indent=2))
        failed = [item for item in result.get("output", []) if item.get("status") == "failed"]
        if result.get("error") or result.get("status") in ("failed", "incomplete") or failed:
            sys.exit("LCore returned an error, incomplete response, or failed tool call; inspect the JSON above.")
    except urllib.error.HTTPError as error:
        print(f"LCore HTTP {error.code}: {error.read().decode()}", file=sys.stderr)
        sys.exit(1)
    except (OSError, http.client.HTTPException) as error:
        sys.exit(f"LCore request failed: {error}")


if __name__ == "__main__":
    main()
