# -*- coding: utf-8 -*-
"""守卫：所有 save_commentary_file_dialog 调用必须显式带 token（第三参数）。

2026-12-18 二次事故：成片列表「保存」按钮调 save_commentary_file_dialog(id, name)
漏了第三参数 token ⇒ Python 侧裸请求 /api/commentary/{cid}/file 无 Authorization
⇒ 被自家登录门禁 401 ⇒ 保存面板选好了位置，文件一个字节都没写盘，用户「保存了却看不到」。

这个 bug 已经复发过两次（2026-12-08 首次修、12-18 又漏）。根因是「带 token」
靠每个调用点手工写，任何新增/改写的调用点都可能再漏。故源码级守卫：
把「每个调用都必须带 token」钉死，任何人再漏写，离线套件立刻红。

覆盖范围：桌面版 / 网页版 / Windows 版三个活跃仓库的 web/app.js（历史 .bak / archive 不算）。
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]          # video-downloader-app
WS = ROOT.parent                                    # WorkBuddy
APP_JS_FILES = [
    ROOT / "web" / "app.js",                        # 桌面版（主仓）
    WS / "video-downloader" / "web" / "app.js",     # 网页版
    WS / "video-downloader-win" / "web" / "app.js", # Windows 版
]
# 合法的 token 实参写法（任一命中即可）
TOKEN_MARKERS = (
    "authBearerToken()",
    "localStorage.getItem('vdl_auth_token')",
    'localStorage.getItem("vdl_auth_token")',
)


def _calls(src: str):
    """提取每个 save_commentary_file_dialog(...) 的完整调用串（括号配平）。"""
    out = []
    for m in re.finditer(r"save_commentary_file_dialog\s*\(", src):
        i = m.end() - 1                     # 指向 '('
        depth, j = 0, i
        while j < len(src):
            if src[j] == "(":
                depth += 1
            elif src[j] == ")":
                depth -= 1
                if depth == 0:
                    out.append(src[i + 1:j])  # 实参部分
                    break
            j += 1
        else:
            out.append("<未闭合>")
    return out


@pytest.mark.parametrize("app_js", APP_JS_FILES, ids=lambda p: p.parents[1].name)
def test_every_dialog_save_call_carries_token(app_js):
    if not app_js.exists():
        pytest.skip(f"仓库不存在: {app_js}")
    src = app_js.read_text(encoding="utf-8")
    calls = _calls(src)
    assert calls, f"未找到任何 save_commentary_file_dialog 调用，守卫路径疑似失效: {app_js}"
    bad = [c for c in calls if not any(mk in c for mk in TOKEN_MARKERS)]
    assert not bad, (
        f"以下保存成片调用漏传 token（会 401、用户保存后看不到文件）: {app_js}\n"
        + "\n".join("  save_commentary_file_dialog(" + c + ")" for c in bad)
    )


def test_guard_sees_all_three_repos():
    """防止守卫悄悄退化成只检查一个仓库。"""
    existing = [p for p in APP_JS_FILES if p.exists()]
    assert len(existing) >= 2, "活跃仓库路径变了，守卫覆盖不足"


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
