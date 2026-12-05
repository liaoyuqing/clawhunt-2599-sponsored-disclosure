# 会员空间平台 · 赞助与品牌合作的明示规则与披露文案渲染

创始人播客栏目的商业合作明示模块。系统只记录**是否合作**与**披露文案**，不存任何金额字段；所有数据均为虚构示例。

## 1. 这个仓库解决什么

| 需求 | 实现 |
| --- | --- |
| `is_sponsored` 为真时 `sponsor_type` 必选、`sponsor_disclosure` 必填且长度 10-80 字 | `app/services/disclosure.py` 的 `validate_sponsorship()`，保存路由统一调用，违规返回 **422** |
| 节目介绍出现可配置背书措辞时保存返回 `warnings` | `build_warnings()` 与 `find_endorsement_keywords()`，默认 推荐购买 / 质量保证 / 担保 / 官方认证，可由环境变量覆盖 |
| 未勾选确认项不得提交审核 | `POST /api/v1/episodes/{id}/submit-review` 校验 `disclaimer_ack`，未勾选返回 **422** |
| 详情接口、RSS description、外部平台元数据导出共用同一渲染函数 | 三处都调用 `render_disclosure(episode)`，站内只有这一份实现 |

## 2. 目录

```text
app/
  config.py                 规则配置（全部来自环境变量）
  factory.py                应用工厂，可注入数据库 URL
  db.py                     Engine / Session
  models.py                 podcast_episode 表模型
  schemas.py                请求/响应模型
  services/disclosure.py    校验函数 + render_disclosure（唯一实现）
  services/channels.py      RSS 与外部平台导出，均调用 render_disclosure
  api/episodes.py           保存 / 详情 / 提交审核 / 平台元数据
  api/feed.py               RSS 源
tests/                      33 个用例
scripts/selfcheck.py        离线自检，直接跑真实路由
docs/checks/                真实运行日志
migrations/                 Alembic 迁移
```

## 3. 运行

需要 Python 3.11 及以上。

```bash
cd clawhunt-2599-sponsored-disclosure
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
```

（Windows 用 .venv\Scripts\ ，macOS 与 Linux 用 .venv/bin/ 。）

启动服务（默认 SQLite 文件库，生产把 DATABASE_URL 指向 PostgreSQL 16）：

```bash
.venv/Scripts/python -m uvicorn app.main:app --reload
```

数据库迁移：

```bash
.venv/Scripts/python -m alembic upgrade head
```

## 4. 测试

```bash
.venv/Scripts/python -m pytest -q
```

预期输出（见 `docs/checks/pytest.log`）：

```text
.................................                                        [100%]
33 passed
```

离线自检（不联网、不连数据库服务器，用一次性 SQLite 文件直接打真实路由）：

```bash
.venv/Scripts/python scripts/selfcheck.py
```

预期最后一行 `EXIT=0`，共 17 项检查全 PASS（见 `docs/checks/selfcheck-output.log`）。

## 5. 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/episodes` | 新建节目，返回 episode 与 warnings |
| PATCH | `/api/v1/episodes/{id}` | 修改节目，同样返回 warnings |
| GET | `/api/v1/episodes/{id}` | 详情，额外返回 disclosure |
| POST | `/api/v1/episodes/{id}/submit-review` | 提交审核，body 为 `{"disclaimer_ack": true}` |
| GET | `/api/v1/episodes/{id}/platform-metadata` | 外部平台元数据，含 disclosure |
| GET | `/api/v1/feed/rss` | RSS 2.0，item description 以合作前缀开头 |

保存被拒时的响应体：

```json
{
  "detail": {
    "code": "sponsorship_validation_failed",
    "errors": [
      {"field": "sponsor_disclosure", "code": "sponsor_disclosure_required", "message": "..."}
    ]
  }
}
```

## 6. 配置项（全部来自环境变量）

| 变量 | 默认值 | 含义 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./var/app.db` | 数据库连接串 |
| `DISCLOSURE_PREFIX` | 【合作内容】 | 统一披露前缀 |
| `SPONSOR_TYPES` | title_sponsor,episode_partner | 允许的合作类型 |
| `SPONSOR_DISCLOSURE_MIN_LEN` | 10 | 披露文案最小长度 |
| `SPONSOR_DISCLOSURE_MAX_LEN` | 80 | 披露文案最大长度 |
| `ENDORSEMENT_KEYWORDS` | 推荐购买,质量保证,担保,官方认证 | 触发 warnings 的背书措辞 |

配置在每次调用时读取，修改环境变量即可生效，不需要改代码。

## 7. 数据约定

业务表 `podcast_episode` 含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除）。**没有任何金额列**，也不存客户名称。

## 8. 已知限制

- 单租户示例：org_id 与 site_id 取固定 UUID。接入真实中台时由网关注入，替换 `app/api/episodes.py` 里的两个默认常量。
- 未做鉴权：审核提交者身份暂未从请求头取，`disclaimer_ack_by` 预留但留空；对接统一鉴权后从令牌写入。
- RSS 只输出标题与披露文案，不含音频附件地址（音频分发不在本单范围）。
- 背书措辞检测是字面包含匹配，不做同义改写识别。
- 默认使用 SQLite 便于离线复跑；连接 PostgreSQL 16 只需设置 `DATABASE_URL`，迁移脚本已同时兼容两种方言。

## 9. 对接点

| 依赖 | 说明 |
| --- | --- |
| 会员数据中台 / 鉴权 | 提供 org_id、site_id 与操作人；本单用固定值代替 |
| 播客音频托管 | RSS 需要音频地址时在此补 enclosure 节点 |
| 外部音频平台 | 消费 `/platform-metadata` 的 disclosure 字段 |
