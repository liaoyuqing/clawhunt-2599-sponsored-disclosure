# 实现说明

## 两条规则，一处实现

`app/services/disclosure.py` 是唯一的规则来源：

- `validate_sponsorship(is_sponsored, sponsor_type, sponsor_disclosure, settings)` 返回违规列表，空列表表示可保存。它不抛 HTTP 异常，路由层负责把列表转成 422，这样单元测试可以直接调函数。
- `render_disclosure(episode)` 返回「前缀 + 披露正文」。前缀由 `DISCLOSURE_PREFIX` 决定；正文已自带前缀时不会重复添加；正文为空时用兜底句，保证前缀不变。

## 三个出口，一个函数

```text
GET /api/v1/episodes/{id}                   -> render_disclosure(episode)
GET /api/v1/feed/rss                        -> build_rss() -> rss_item_description() -> render_disclosure(episode)
GET /api/v1/episodes/{id}/platform-metadata -> platform_metadata() -> render_disclosure(episode)
```

`app/services/channels.py` 里没有前缀字面量，也没有自己拼字符串；`test_channels_delegate_to_a_single_implementation` 与 `test_no_duplicate_renderer_in_the_code_base` 会扫描源码来保证这一点。

## 确认项

`POST /api/v1/episodes/{id}/submit-review` 的 body 是 `{"disclaimer_ack": true}`。

- 节目介绍命中背书措辞且未勾选：422，`code=disclaimer_not_acknowledged`，`errors[0].keywords` 回带命中的词。
- 节目介绍命中背书措辞且已勾选：状态转 `in_review`，写 `disclaimer_ack_at`。
- 节目介绍没有命中：不需要勾选，直接可提交。
- 任何一次修改 `summary` 都会清空 `disclaimer_ack_at`，避免旧确认被复用到新文案。

## 为什么没有金额字段

需求明确「系统只记录是否合作与披露文案，不存金额字段」。`podcast_episode` 表、响应模型、平台元数据导出里都没有价格、金额或费率键；`scripts/selfcheck.py` 的 scope no money field is exported 一项会对导出键做名称扫描，防止后续误加。
