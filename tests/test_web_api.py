"""Live HTTP server integration tests for web_app.py."""
from __future__ import annotations

import shutil
import threading
import time
from pathlib import Path

import requests

from web_app import create_server


def test_live_web_api_end_to_end(tmp_path: Path) -> None:
    # Copy web/index.html into isolated temp workspace
    repo_root = Path(__file__).resolve().parent.parent
    (tmp_path / "web").mkdir()
    shutil.copy2(repo_root / "web" / "index.html", tmp_path / "web" / "index.html")

    server = create_server(host="127.0.0.1", port=0, project_root=tmp_path)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    try:
        # 1. Home HTML & health check
        r_home = requests.get(f"{base}/", timeout=5)
        assert r_home.status_code == 200
        assert "AI 小说工坊" in r_home.text

        r_health = requests.get(f"{base}/api/health", timeout=5)
        assert r_health.status_code == 200
        assert r_health.json()["ok"] is True

        # 2. Config get & connection test (demo mode)
        r_cfg = requests.get(f"{base}/api/config", timeout=5)
        assert r_cfg.status_code == 200
        assert "deepseek" in r_cfg.json()["presets"]

        r_test = requests.post(
            f"{base}/api/test-connection", json={"provider": "demo"}, timeout=5
        )
        assert r_test.status_code == 200
        assert r_test.json()["ok"] is True

        # 3. Create project
        r_create = requests.post(
            f"{base}/api/projects",
            json={
                "title": "端到端测试小说",
                "genre": "悬疑奇幻",
                "keywords": "怀表,钟楼",
                "num_chapters": 2,
                "words_per_chapter": 1200,
            },
            timeout=5,
        )
        assert r_create.status_code == 201
        pid = r_create.json()["project"]["id"]

        # 4. Trigger full async generation & poll job
        r_gen = requests.post(
            f"{base}/api/projects/{pid}/generate",
            json={"mode": "full", "resume": True},
            timeout=5,
        )
        assert r_gen.status_code == 202
        job_id = r_gen.json()["job_id"]

        final_job = None
        for _ in range(40):
            j = requests.get(f"{base}/api/jobs/{job_id}", timeout=5).json()
            if j["status"] in ("completed", "failed"):
                final_job = j
                break
            time.sleep(0.1)
        assert final_job is not None
        assert final_job["status"] == "completed", final_job

        # 5. Fetch generated project & edit chapter 1
        proj = requests.get(f"{base}/api/projects/{pid}", timeout=5).json()["project"]
        assert len(proj["chapters"]) == 2
        assert len(proj["summaries"]) == 2

        r_edit = requests.put(
            f"{base}/api/projects/{pid}/chapter",
            json={"chapter": 1, "title": "第1章 精修版", "content": "这是人工精修后的第一章内容。"},
            timeout=5,
        )
        assert r_edit.status_code == 200
        assert r_edit.json()["project"]["chapters"]["1"]["title"] == "第1章 精修版"

        # 6. Export Markdown & TXT
        r_md = requests.get(f"{base}/api/projects/{pid}/export?format=md", timeout=5)
        assert r_md.status_code == 200
        assert "# 端到端测试小说" in r_md.text
        assert "精修版" in r_md.text

        # 7. Delete project cleanly
        r_del = requests.delete(f"{base}/api/projects/{pid}", timeout=5)
        assert r_del.status_code == 200
        assert requests.get(f"{base}/api/projects", timeout=5).json()["projects"] == []
    finally:
        server.shutdown()
        server.server_close()
