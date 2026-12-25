# Claude Code 等待权限确认时，提醒自己回到终端

你正在等一项长任务，终端也在等你。这个独立插件只在 Claude Code 发出权限等待通知时，尝试向自己的 WxPusher 发送下面这句话。

> Claude Code 有权限请求待确认，请回到终端查看。

普通空闲、回复结束和工具执行完成都不发。插件只听 `Notification` 中的 `permission_prompt`，不会回答权限请求。请回到终端核对实际命令和范围。提醒到达时请求也可能已经处理完了。

WxPusher 团队独立维护，AI 辅助开发、测试和编写说明。通过本仓库的第三方插件目录安装。未获 Anthropic 官方目录收录或认证。[English quick start](#english-quick-start)

[手机没响，重跑会收到两条吗？](WAIT-CHECK.md) 用同一份合成输入对照缺少配置、目标拒绝和请求超时。无需启动 Claude Code 或发出消息。

## 先看效果，不需要账号

在审阅过的本版源码根目录运行。只读两个合成事件，不加载对话或令牌，不联网。

```sh
printf '%s\n' '{"hook_event_name":"Notification","notification_type":"permission_prompt"}' | /usr/bin/python3 -I -B plugins/wxpusher-wait/notify.py --preview
printf '%s\n' '{"hook_event_name":"Notification","notification_type":"idle_prompt"}' | /usr/bin/python3 -I -B plugins/wxpusher-wait/notify.py --preview
```

第一行显示上方的固定文字，第二行显示 `skip`。这一步验证筛选，不能验证手机收件。

## 首次安装

1. 在可信的个人 macOS 或 Linux 环境，确认 `/usr/bin/python3` 是 Python 3.9 或更新版本，能使用系统 CA 直连 WxPusher HTTPS。使用支持插件配置、敏感选项和命令参数数组的 Claude Code 终端版本。本文使用 2.1.319 进行本地格式校验。请先检查插件来源、[清单](plugins/wxpusher-wait/.claude-plugin/plugin.json)、[事件配置](plugins/wxpusher-wait/hooks/hooks.json)和[脚本](plugins/wxpusher-wait/notify.py)。
2. 在 [WxPusher 官网](https://wxpusher.zjiecode.com/?utm_source=github&utm_medium=integration&utm_campaign=claude-wait-202612&utm_content=home) 下载客户端并登录，在「我的 → SPT」找到[个人推送令牌](https://wxpusher.zjiecode.com/docs/spt.html)。**只填在插件的敏感配置框中**，不要贴进提示词、命令、项目设置、截图或问题反馈。
3. 在你信任的测试仓库中打开交互式 Claude Code，执行以下两条斜杠命令。第一条在个人设置中添加版本固定的独立目录，第二条打开插件管理界面。

```text
/plugin marketplace add cicdworker/claude-wxpusher-alert#v0.1.0
/plugin
```

4. 在 Discover 找到 `wxpusher-wait`，来源应为 `cicdworker-notices`。优先选择仅自己在当前仓库使用的 **local** 范围。它会记录本地启用配置。若目录或权限受组织管理，不要绕过限制。确认信任后才安装。在配置窗口「WxPusher SPT」填写令牌并保存。若未提示，请在 Installed 中选择插件并打开 Configure。若看不到敏感配置框，停止配置并核对版本。
5. 新开会话，检查 `/hooks` 里的 Notification。下一次正常使用中遇到权限请求时，留在提示处，几秒内不要输入，等 Claude Code 自身发出通知。到同一账号的 WxPusher 消息列表核对文字和时间，再回到终端自行决定。无需为测试放宽权限或运行危险指令。

## 复用、排查与停用

| 现象 | 先核对 |
| --- | --- |
| 一轮回答结束了，没收到提醒 | 本插件不订阅 Stop。只在权限等待时提醒。 |
| 权限窗口一闪而过 | 终端中的权限通知通常有约 6 秒延迟，键盘输入会推迟它，提前处理可能根本没有事件。 |
| 等待很久仍没收到 | 核实插件作用范围、配置是否完成、解释器路径及 HTTPS 连接。先看消息列表，再决定是否需要重新验证。 |
| 消息列表里有，锁屏安静 | 检查客户端、系统通知权限和勿扰设置。 |
| 同一件事收到两次 | 先检查此前手写的 Hook、其他插件或多个会话。每个符合条件的事件尝试发送一次，不跨进程去重。 |

保留首次配置即可在所选范围里继续使用。要暂停，在 `/plugin` 的 Installed 里停用。要移除，卸载插件并在 Marketplaces 移除不再需要的独立目录。请另行核对已保存凭据是否仍保留，必要时在 WxPusher 重置令牌并更新其他依赖它的工具。

## 发送范围与已验证项

- Claude Code 把事件 JSON 交给脚本。脚本只用事件名与通知类型筛选，不打开会话文件，不转发命令、路径、消息原文、会话编号或工具输入。事件超过 1 MiB 会跳过。
- SPT 是插件声明的敏感选项，Claude Code 将其交给凭据存储，并通过钩子子进程环境提供。令牌需要以 `SPT_` 开头，后接 8 至 240 个英文字母、数字、短横线或下划线。使用可信机器，注意同一用户的进程、调试工具和备份仍可能接触凭据。
- 只向 `https://wxpusher.zjiecode.com/api/send/message/simple-push` 发送个人令牌、固定文字和文本类型。收到消息会透露正在使用 Claude Code 及大致时间。无代理转发、重定向和自动重试。异步通知可能丢失或迟到。
- 只有 HTTP 200 且响应顶层与唯一目标的整数码均为 1000、可选成功标记也通过才视为受理。超时或返回异常时，实际仍可能送达。受理不代表设备已收到。
- 使用 `/usr/bin/python3 -I -B test_wait.py` 运行离线测试，网络层由模拟对象替换。本版做了清单、过滤、请求内容、异常和返回码检查，未在真实会话中启用、实发或验证设备收件。

参考 [Claude Code 通知事件](https://code.claude.com/docs/en/hooks#notification)、[插件配置字段](https://code.claude.com/docs/en/plugins/manifest-reference) 和 [安装说明](https://code.claude.com/docs/en/plugins/install)。

## English quick start

The WxPusher team maintains this independent Claude Code plugin with AI assistance. It sends one fixed Chinese reminder when a permission prompt notification fires. It never grants or denies permission. Review the pending operation in your terminal. Idle and Stop events are ignored.

Review the source on a trusted personal Linux or macOS machine with Python 3.9+ at `/usr/bin/python3`. Run the two preview commands above from the repository root. Expect a fixed message and then `skip`. The previews need no credentials or network.

In an interactive terminal, add the pinned marketplace shown above, open `/plugin`, and install `wxpusher-wait` from `cicdworker-notices` at local scope. Get your SPT from Me → SPT in [WxPusher](https://wxpusher.zjiecode.com/). Enter it only in the masked plugin configuration. Restart the session and check the message list the next time you leave a permission prompt pending for several seconds.

Only the personal token, fixed text and text type go to WxPusher. Timing reveals activity. Each matching event is attempted once. No redirects or retries. Disable it under Installed to pause. Validation used synthetic events and mocked HTTPS. Live sessions and device delivery remain untested.
