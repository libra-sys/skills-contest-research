# -*- coding: utf-8 -*-
"""将 DevTools 复制的 TSV cookie 数据转换为 Playwright storage_state JSON。"""
import json, sys, os
from datetime import datetime, timezone

TSV_DATA = r"""a1	19b89148a948uxvxah6qpr1b19q3a318jkr9x7ztk50000191537	.xiaohongshu.com	/	2027-01-04T12:56:23.000Z	54						Medium
abRequestId	383db9f6-7290-512b-ab79-92c5e8e0eb7c	.xiaohongshu.com	/	2027-01-04T12:56:22.544Z	47						Medium
access-token-creator.xiaohongshu.com	customer.creator.AT-68c517677965875163693060zq1fs59cgxfxzehg	.xiaohongshu.com	/	2026-09-24T13:48:55.271Z	96	✓					Medium
acw_tc	0ad58d5117891782868743117e2bc6357a06b938c21f4051326287740ef5d4	so.xiaohongshu.com	/	2026-09-12T02:28:11.988Z	68	✓					Medium
acw_tc	0a00d5b317891782840122976e873576db964558f54cf0bee684c297ebb661	www.xiaohongshu.com	/	2026-09-12T02:28:09.162Z	68	✓					Medium
acw_tc	0a0b118017891782861492979eaf12e257d531434ef538c8dfe4ea46c9d3f2	edith.xiaohongshu.com	/	2026-09-12T02:28:11.241Z	68	✓					Medium
customerClientId	326358066787469	.xiaohongshu.com	/	2027-02-25T12:44:10.675Z	31	✓					Medium
ets	1788074467603	.xiaohongshu.com	/	2026-09-29T07:21:07.603Z	16						Medium
galaxy_creator_session_id	ClAgU9ZpbxoEdpIsF6AE0v5B8Z5rjktg2MCS	.xiaohongshu.com	/	2026-09-24T13:48:56.271Z	61	✓					Medium
galaxy.creator.beaker.session.id	1787665736541081853209	.xiaohongshu.com	/	2026-09-24T13:48:56.271Z	54	✓					Medium
gid	yjDYjy4jjSVjyjDYjy4Y0TWuj4Y7ChC0xKAUF9TFyDyjAj28q0qyYC888yjy2qW8jifi0qJf	.xiaohongshu.com	/	2027-10-17T01:58:24.727Z	75						Medium
id_token	VjEAAETe2XgGVBHsFVAEp6sb2v8nNyszgshDe0dvi5++We2o0jdNkhQGPNRryhLbYj48R+22Wk3NWj5EiMdW1K9ZsMmoay7HPsvebK+EAttsH3KCZwfZukKFA9GqYSWanxNncWtA	.xiaohongshu.com	/	2027-09-11T16:06:48.862Z	144	✓	✓				Medium
loadts	1789178291046	.xiaohongshu.com	/	2027-09-12T01:58:11.000Z	19						Medium
sec_poison_id	6f8a8fd1-b12c-4c23-bd7e-774979088cc9	.xiaohongshu.com	/	2026-09-12T02:22:54.000Z	49						Medium
unread	{%22ub%22:%226aa2696f0000000026014443%22%2C%22ue%22:%226a99a58c000000002b01e685%22%2C%22uc%22:29}	.xiaohongshu.com	/	会话	103						Medium
web_session	0400698f4063bf56016c7a6f91384b3cdfa69e	.xiaohongshu.com	/	2027-09-11T16:06:48.862Z	49	✓	✓				Medium
webBuild	6.52.1	.xiaohongshu.com	/	会话	14						Medium
webId	7efa43a08150fbd7e754ef99fd26c239	.xiaohongshu.com	/	2027-01-04T12:56:23.000Z	37						Medium
websectiga	984412fef754c018e472127b8effd174be8a5d51061c991aadd200c69a2801d6	.xiaohongshu.com	/	2026-09-15T02:12:49.000Z	74						Medium
x-rednote-datactry	CN	.xiaohongshu.com	/	2027-09-11T16:06:48.862Z	20	✓	✓				Medium
x-rednote-holderctry	CN	.xiaohongshu.com	/	2027-09-11T16:06:48.862Z	22	✓	✓				Medium
x-user-id-creator.xiaohongshu.com	5e3420f7000000000100513a	.xiaohongshu.com	/	2027-09-29T13:48:56.270Z	57	✓					Medium
xsecappid	xhs-pc-web	.xiaohongshu.com	/	2027-09-12T01:58:11.000Z	19						Medium"""

def iso_to_unix(iso_str):
    """ISO 8601 → Unix timestamp; 会话/空 → -1"""
    if not iso_str or iso_str == '会话' or iso_str.strip() == '':
        return -1
    try:
        # 处理带毫秒的 ISO 格式
        s = iso_str.strip().replace('Z', '+00:00')
        dt = datetime.fromisoformat(s)
        return int(dt.timestamp())
    except:
        return -1

cookies = []
for line in TSV_DATA.strip().split('\n'):
    parts = line.split('\t')
    if len(parts) < 8:
        continue
    name = parts[0].strip()
    value = parts[1].strip()
    domain = parts[2].strip()
    path = parts[3].strip()
    expires_raw = parts[4].strip() if len(parts) > 4 else ''
    # httpOnly: index 6, secure: index 7
    http_only = '✓' in (parts[6].strip() if len(parts) > 6 else '')
    secure = '✓' in (parts[7].strip() if len(parts) > 7 else '')
    # sameSite: index 8 (may be blank)
    same_site = parts[8].strip() if len(parts) > 8 else ''
    if not same_site or same_site in ('', '-'):
        same_site = 'Lax'

    cookies.append({
        "name": name,
        "value": value,
        "domain": domain,
        "path": path,
        "expires": iso_to_unix(expires_raw),
        "httpOnly": http_only,
        "secure": secure,
        "sameSite": same_site,
    })

state = {"cookies": cookies, "origins": []}
out_path = r"I:\技能赛\crawlers\xiaohongshu\cookies.json"
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(state, f, ensure_ascii=False, indent=2)

names = [c["name"] for c in cookies]
print(f"[OK] 已写入 {out_path}")
print(f"     共 {len(cookies)} 条 cookie")
print(f"     含 web_session: {'web_session' in names}")
print(f"     关键 cookie: {[n for n in ['web_session','a1','webId','gid','id_token'] if n in names]}")
