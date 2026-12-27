"""Submit only reviewed, local character-workflow API graphs to ComfyUI."""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

NODES = {
    "CLIPLoader", "CLIPTextEncode", "EmptyLTXVLatentVideo", "LTXVAddGuide",
    "LTXVConcatAVLatent", "LTXVConditioning", "LTXVCropGuides",
    "LTXVDualCFGGuider", "LTXVEmptyLatentAudio", "LTXVPreprocess",
    "LTXVSeparateAVLatent", "LoadImage", "ManualSigmas", "RandomNoise",
    "SamplerCustomAdvanced", "SamplerEulerAncestral", "UNETLoader",
    "VAEDecodeTiled", "VAELoader", "VHS_VideoCombine",
}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def local_base(value):
    u = urlsplit(value)
    if (u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost", "::1")
            or u.username is not None or u.password is not None or u.path not in ("", "/")
            or u.query or u.fragment or not u.port or not 1 <= u.port <= 65535):
        raise ValueError("Use a local HTTP ComfyUI address with an explicit port.")
    # Canonicalize localhost to a literal loopback address; avoid DNS resolution.
    host = "[::1]" if u.hostname == "::1" else "127.0.0.1"
    return f"http://{host}:{u.port}"

def safe_filename(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_.-]+", value)) and ".." not in value

def validated_graph(path):
    if path.stat().st_size > 1024 * 1024:
        raise ValueError("Graph exceeds 1 MiB safety limit.")
    graph = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(graph, dict) or not 1 <= len(graph) <= 64:
        raise ValueError("Unexpected graph structure.")
    for key, node in graph.items():
        if not isinstance(node, dict) or node.get("class_type") not in NODES or not isinstance(node.get("inputs"), dict):
            raise ValueError(f"Unknown node at {key}; review graph before running.")
        typ, inputs = node["class_type"], node["inputs"]
        if typ == "LoadImage" and not safe_filename(inputs.get("image")):
            raise ValueError("LoadImage must use a plain filename in ComfyUI's input folder.")
        if typ in {"UNETLoader", "CLIPLoader", "VAELoader"}:
            field = {"UNETLoader":"unet_name", "CLIPLoader":"clip_name", "VAELoader":"vae_name"}[typ]
            if not safe_filename(inputs.get(field)):
                raise ValueError("Model selection must use a plain filename.")
        if typ == "VHS_VideoCombine":
            prefix = inputs.get("filename_prefix")
            if not isinstance(prefix, str) or not re.fullmatch(r"CharacterWorkflow/[A-Za-z0-9_-]+", prefix):
                raise ValueError("Use an output prefix under CharacterWorkflow/ without traversal.")
        for value in inputs.values():
            if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and value[0] not in graph:
                raise ValueError(f"Missing source node {value[0]}.")
    return graph

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt", type=Path, help="Reviewed ComfyUI API prompt JSON")
    parser.add_argument("--url", default="http://127.0.0.1:8188", help="Your own local ComfyUI server")
    parser.add_argument("--check-only", action="store_true", help="Validate syntax and nodes without network or rendering")
    parser.add_argument("--yes", action="store_true", help="Submit without interactive prompt after local device/queue check")
    args = parser.parse_args()
    try:
        base = local_base(args.url)
        graph = validated_graph(args.prompt)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
    if args.check_only:
        print(f"Graph checked: {len(graph)} allowed nodes; no network contacted.")
        return
    # Never use environment proxies or follow redirects. Send only to literal loopback.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    def get(path):
        with opener.open(base + path, timeout=30) as response:
            return json.load(response)
    q = get("/queue")
    if q.get("queue_running") or q.get("queue_pending"):
        raise SystemExit("ComfyUI is busy; try when idle.")
    print("Devices:", [x.get("name") for x in get("/system_stats").get("devices", [])])
    if not args.yes and input("Submit this rendering task to your local ComfyUI? [y/N] ").strip().lower() != "y":
        print("Not submitted."); return
    payload = json.dumps({"prompt": graph}).encode()
    req = Request(base + "/prompt", data=payload, headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=30) as response:
        job = json.load(response)
    print("Submitted:", job["prompt_id"])
    for _ in range(1200):
        h = get("/history/" + job["prompt_id"]).get(job["prompt_id"])
        if h:
            print(json.dumps({"status": h.get("status"), "outputs": h.get("outputs")}, ensure_ascii=False, indent=2))
            if not h.get("status", {}).get("completed"):
                raise SystemExit("Rendering did not complete. Check ComfyUI.")
            return
        time.sleep(3)
    raise SystemExit("Timed out waiting; inspect ComfyUI output, don't immediately resubmit.")

if __name__ == "__main__":
    main()
