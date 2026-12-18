"""Local Web UI & REST API server for AI Novel Generator (zero external web framework required)."""
from __future__ import annotations

import argparse
import json
import shutil
import threading
import urllib.parse
import uuid
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional

from generator import __version__
from generator.chapter_maker import NovelPipeline
from generator.config import LLMConfig, PROVIDER_PRESETS, load_config, save_config
from generator.memory_store import NovelProjectStore, list_projects, slugify_project_id
from generator.model_api import LLMClient


class JobManager:
    """Thread-safe tracker for asynchronous generation jobs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, Dict[str, Any]] = {}

    def create(self, project_id: str, mode: str) -> str:
        job_id = uuid.uuid4().hex[:12]
        with self._lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "project_id": project_id,
                "mode": mode,
                "status": "running",
                "message": "任务已启动，正在初始化...",
                "step": 0,
                "total": 1,
                "error": "",
            }
        return job_id

    def update(self, job_id: str, **kwargs: Any) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(kwargs)

    def get(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None


def _safe_project_id(raw_id: str) -> str:
    pid = urllib.parse.unquote(raw_id).strip()
    if not pid or "/" in pid or "\\" in pid or ".." in pid:
        raise ValueError("非法的项目 ID")
    return pid


def make_handler(project_root: Path, jobs: JobManager):
    web_dir = project_root / "web"
    novels_dir = project_root / "novels"
    novels_dir.mkdir(parents=True, exist_ok=True)

    class NovelRequestHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal output clean unless debugging
            pass

        def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(
            self,
            data: bytes,
            content_type: str,
            status: int = HTTPStatus.OK,
            extra_headers: Optional[Dict[str, str]] = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            body = self.rfile.read(length)
            return json.loads(body.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)

            try:
                if path in ("/", "/index.html"):
                    index_file = web_dir / "index.html"
                    if not index_file.is_file():
                        self._send_json({"error": "web/index.html 不存在"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_bytes(
                        index_file.read_bytes(), "text/html; charset=utf-8"
                    )
                    return

                if path == "/api/health":
                    self._send_json({"ok": True, "version": __version__})
                    return

                if path == "/api/config":
                    cfg = load_config(project_root)
                    self._send_json(
                        {
                            "config": cfg.to_public_dict(),
                            "presets": PROVIDER_PRESETS,
                        }
                    )
                    return

                if path == "/api/projects":
                    self._send_json({"projects": list_projects(novels_dir)})
                    return

                if path.startswith("/api/jobs/"):
                    job_id = path.split("/api/jobs/", 1)[1].strip("/")
                    job = jobs.get(job_id)
                    if not job:
                        self._send_json({"error": "任务不存在"}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(job)
                    return

                if path.startswith("/api/projects/"):
                    rest = path[len("/api/projects/") :]
                    parts = [p for p in rest.split("/") if p]
                    if not parts:
                        self._send_json({"error": "缺少项目 ID"}, HTTPStatus.BAD_REQUEST)
                        return
                    pid = _safe_project_id(parts[0])
                    store = NovelProjectStore(novels_dir, pid)
                    if not store.exists():
                        self._send_json({"error": "项目不存在"}, HTTPStatus.NOT_FOUND)
                        return

                    if len(parts) == 1:
                        self._send_json({"project": store.load()})
                        return

                    if len(parts) == 2 and parts[1] == "export":
                        fmt = (query.get("format", ["txt"])[0] or "txt").lower()
                        if fmt not in ("txt", "md"):
                            fmt = "txt"
                        data = store.load()
                        out_path = store.export_merged(data, fmt=fmt)
                        mime = (
                            "text/markdown; charset=utf-8"
                            if fmt == "md"
                            else "text/plain; charset=utf-8"
                        )
                        encoded_name = urllib.parse.quote(out_path.name)
                        self._send_bytes(
                            out_path.read_bytes(),
                            mime,
                            extra_headers={
                                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"
                            },
                        )
                        return

                self._send_json({"error": f"未找到路由: {path}"}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path

            try:
                body = self._read_json()

                if path == "/api/config":
                    cur = load_config(project_root)
                    provider = str(body.get("provider", cur.provider)).strip().lower()
                    cur.provider = provider
                    if "base_url" in body:
                        cur.base_url = str(body.get("base_url") or "").strip()
                    if "model" in body:
                        cur.model = str(body.get("model") or "").strip()
                    if body.get("api_key"):
                        cur.api_key = str(body["api_key"]).strip()
                    elif body.get("clear_api_key"):
                        cur.api_key = ""
                    if "temperature" in body:
                        cur.temperature = float(body["temperature"])
                    if "max_tokens" in body:
                        cur.max_tokens = int(body["max_tokens"])

                    preset = PROVIDER_PRESETS.get(provider)
                    if preset:
                        if not cur.base_url:
                            cur.base_url = preset["base_url"]
                        if not cur.model:
                            cur.model = preset["model"]
                    save_config(cur, project_root)
                    self._send_json({"ok": True, "config": cur.to_public_dict()})
                    return

                if path == "/api/test-connection":
                    cur = load_config(project_root)
                    test_cfg = LLMConfig(
                        provider=str(body.get("provider", cur.provider)).strip().lower(),
                        api_key=str(body.get("api_key") or cur.api_key).strip(),
                        base_url=str(body.get("base_url", cur.base_url)).strip(),
                        model=str(body.get("model", cur.model)).strip(),
                        timeout=20,
                        max_retries=1,
                    )
                    ok, msg = LLMClient(test_cfg).test_connection()
                    self._send_json({"ok": ok, "message": msg})
                    return

                if path == "/api/projects":
                    title = str(body.get("title", "")).strip() or "未命名小说"
                    genre = str(body.get("genre", "")).strip() or "悬疑奇幻"
                    raw_kw = body.get("keywords", [])
                    if isinstance(raw_kw, str):
                        keywords = [
                            k.strip()
                            for k in raw_kw.replace("，", ",").split(",")
                            if k.strip()
                        ]
                    else:
                        keywords = [str(k).strip() for k in raw_kw if str(k).strip()]
                    num_chapters = int(body.get("num_chapters", 3))
                    words_per_chapter = int(body.get("words_per_chapter", 1500))
                    style_notes = str(body.get("style_notes", "")).strip()

                    pid = slugify_project_id(title)
                    store = NovelProjectStore(novels_dir, pid)
                    data = store.create(
                        title=title,
                        genre=genre,
                        keywords=keywords,
                        num_chapters=num_chapters,
                        words_per_chapter=words_per_chapter,
                        style_notes=style_notes,
                    )
                    self._send_json({"ok": True, "project": data}, HTTPStatus.CREATED)
                    return

                if path.startswith("/api/projects/") and path.endswith("/generate"):
                    pid_part = path[len("/api/projects/") : -len("/generate")].strip("/")
                    pid = _safe_project_id(pid_part)
                    store = NovelProjectStore(novels_dir, pid)
                    if not store.exists():
                        self._send_json({"error": "项目不存在"}, HTTPStatus.NOT_FOUND)
                        return

                    mode = str(body.get("mode", "full")).strip().lower()
                    resume = bool(body.get("resume", True))
                    chapter_num = int(body.get("chapter_num", 1))
                    guidance = str(body.get("guidance", "")).strip()

                    job_id = jobs.create(pid, mode)
                    cfg = load_config(project_root)

                    def _worker() -> None:
                        try:
                            pipeline = NovelPipeline(store, cfg)

                            def _cb(msg: str, step: int, total: int) -> None:
                                jobs.update(job_id, message=msg, step=step, total=total)

                            if mode == "bible":
                                _cb("正在生成世界观与核心人设...", 0, 1)
                                pipeline.generate_bible()
                                _cb("世界观与人设已更新！", 1, 1)
                            elif mode == "outline":
                                _cb("正在规划分章大纲...", 0, 1)
                                pipeline.generate_outline()
                                _cb("分章大纲已生成！", 1, 1)
                            elif mode == "chapter":
                                _cb(f"正在撰写第 {chapter_num} 章并同步连贯记忆...", 0, 1)
                                pipeline.generate_single_chapter(
                                    chapter_num, guidance=guidance
                                )
                                _cb(f"第 {chapter_num} 章生成完成！", 1, 1)
                            else:
                                pipeline.run_full_pipeline(resume=resume, progress_cb=_cb)

                            jobs.update(job_id, status="completed")
                        except Exception as exc:
                            jobs.update(
                                job_id,
                                status="failed",
                                error=str(exc),
                                message=f"生成中断：{exc}",
                            )

                    threading.Thread(target=_worker, daemon=True).start()
                    self._send_json({"ok": True, "job_id": job_id}, HTTPStatus.ACCEPTED)
                    return

                self._send_json({"error": f"未找到路由: {path}"}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_PUT(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path

            try:
                body = self._read_json()
                if path.startswith("/api/projects/"):
                    rest = path[len("/api/projects/") :]
                    parts = [p for p in rest.split("/") if p]
                    if len(parts) == 2:
                        pid = _safe_project_id(parts[0])
                        store = NovelProjectStore(novels_dir, pid)
                        if not store.exists():
                            self._send_json({"error": "项目不存在"}, HTTPStatus.NOT_FOUND)
                            return
                        data = store.load()
                        if parts[1] == "bible":
                            if "story_bible" in body:
                                data["story_bible"] = body["story_bible"]
                            if "character_states" in body and isinstance(
                                body["character_states"], dict
                            ):
                                data["character_states"] = body["character_states"]
                            store.save(data)
                            self._send_json({"ok": True, "project": data})
                            return
                        if parts[1] == "chapter":
                            ch_num = int(body["chapter"])
                            title = str(body.get("title") or f"第{ch_num}章")
                            content = str(body.get("content") or "")
                            store.save_chapter_text(ch_num, title, content)
                            data.setdefault("chapters", {})[str(ch_num)] = {
                                "chapter": ch_num,
                                "title": title,
                                "content": content,
                                "word_count": len(content),
                            }
                            store.save(data)
                            self._send_json({"ok": True, "project": data})
                            return
                self._send_json({"error": f"未找到路由: {path}"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            try:
                if path.startswith("/api/projects/"):
                    pid = _safe_project_id(path[len("/api/projects/") :].strip("/"))
                    target = (novels_dir / pid).resolve()
                    if target.parent != novels_dir.resolve() or not target.is_dir():
                        self._send_json({"error": "项目不存在"}, HTTPStatus.NOT_FOUND)
                        return
                    shutil.rmtree(target)
                    self._send_json({"ok": True})
                    return
                self._send_json({"error": f"未找到路由: {path}"}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)

    return NovelRequestHandler


def create_server(
    host: str = "127.0.0.1", port: int = 8765, project_root: Optional[Path] = None
) -> ThreadingHTTPServer:
    root = (project_root or Path(__file__).resolve().parent).resolve()
    jobs = JobManager()
    handler_cls = make_handler(root, jobs)
    return ThreadingHTTPServer((host, port), handler_cls)


def run_web_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    project_root: Optional[Path] = None,
) -> None:
    server = create_server(host=host, port=port, project_root=project_root)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}"
    print("=" * 56)
    print(f"  AI Novel Generator v{__version__} 本地创作工作台已启动")
    print(f"  访问地址: {url}")
    print("  按 Ctrl+C 可随时停止服务")
    print("=" * 56)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已安全停止。")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Novel Generator 本地 Web 工作台")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开浏览器")
    args = parser.parse_args()
    run_web_server(host=args.host, port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
