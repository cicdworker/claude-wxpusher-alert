# Claude Code 在等你，手机怎么没响？重跑一次会不会收到两条？

假设权限提醒已经发出了请求，但等回复时超时。你又手动跑了一遍，第二次收到「已受理」。这时能确定手机只会收到一条吗？

在下方练习里，**同一份合成输入可以被处理两次**。我们会逐步区分有没有触发脚本、有没有发请求、应答说了什么。请勿用真实权限请求做重复发送实验。

## 在本机跑一次

使用 macOS 或 Linux 和 Python 3.9 及以上版本。保存并审阅本仓库中包含以下文件的源码。原版插件无需修改或安装，练习是 v0.1.0 发布后补充的文件。

```text
wait_replay.py
plugins/wxpusher-wait/notify.py
plugins/wxpusher-wait/hooks/hooks.json
```

在包含 [wait_replay.py](wait_replay.py) 的目录里运行。无需使用 Claude Code、输入任何事件、配置令牌或联网。

```sh
/usr/bin/python3 -I -B -S wait_replay.py
```

脚本核对 v0.1.0 版的[匹配规则](plugins/wxpusher-wait/hooks/hooks.json)和[通知脚本](plugins/wxpusher-wait/notify.py)指纹。它只模拟该规则的事件筛选，命中后调用原脚本的 `run`。插件看到的是内存中的合成环境、模拟计时器、TLS 和 HTTP 对象。每次调用都重建这些对象。练习会检查请求内容仅含合成选项、固定文字和文本类型，最后应显示 `Checks passed`。如果版本检查失败，请先对照原版文件，不要跳过校验。请勿把练习本身装成 Hook。

## 先看最后两行

每一行都从头独立回放。默认第一次在**模拟请求发出后**等应答超时。

| 做法 | 脚本调用 Calls | 模拟请求 POST | 确认受理 Accepted | 等应答超时 Unknown |
| --- | ---: | ---: | ---: | ---: |
| `stop-here`，到此停下 | 1 | 1 | 0 | 1 |
| `manually-run-again`，人为再跑一次，第二次受理 | 2 | 2 | 1 | 1 |

第二次成功没有消除第一次的不确定性。第一次可能已受理，两条提醒仍有可能到达。插件本身不自动重试。真实使用中出现超时，先回到终端看请求是否仍在等待，再查看同一账号的消息列表与时间。

试着只改变第一次的结果。第二次仍然模拟受理。

```sh
/usr/bin/python3 -I -B -S wait_replay.py --first unset
/usr/bin/python3 -I -B -S wait_replay.py --first rejected
/usr/bin/python3 -I -B -S wait_replay.py --first accepted
```

- `unset` 模拟第一次缺少插件选项，第二次已配置。两次调用合计只有 **1** 次请求。
- `rejected` 模拟第一次 HTTP 200、顶层成功、单个目标返回失败。两次调用合计 **2** 次请求、**1** 次确认受理，超时数为 **0**。
- `accepted` 模拟两次都受理。观察 `same-input-twice`，两行计数相同。两个独立调用各处理一次相同输入。插件没有跨调用去重，无法据此推断 Claude Code 会为同一次权限提示调用两次。

## 再回头看前八行

| 现象 | 对照行 | 排查顺序 |
| --- | --- | --- |
| 看到权限窗口，脚本没运行 | `no-event`、`request-only` | 这个插件监听 `Notification` 的 `permission_prompt`。单独一个 `PermissionRequest` 不匹配。终端中通常要等约 6 秒没有键盘输入，输入会推迟通知。练习没模拟这段时间。 |
| 普通空闲时没响 | `idle-only`、`one-match` | 空闲通知会被跳过。在一次权限等待后再跟一次空闲，也只有第一次匹配。 |
| 脚本运行了却没有请求 | `option-missing` | 确认作用范围和插件的敏感配置是否完成。不要打印配置值或粘贴真实 Hook 输入。 |
| 相同短句来了两次 | `same-input-twice` | 不同请求的固定文字也一样。先核对时间和并行会话，再在 `/hooks` 核对是否另有手写脚本或插件处理同类通知。 |
| 请求发出后仍未确认 | `target-rejected`、`reply-timeout` | 检查配置与网络。表中 Unknown 只统计模拟超时，目标拒绝另有场景。练习没有访问消息列表，所有数字都不能证明设备收到消息。 |

终端通知的触发条件见 [Claude Code 官方 Notification 说明](https://code.claude.com/docs/en/hooks#notification)。这些列只存在于合成演练，不是插件运行日志。

## 需要在自己的手机上验证时

从 [WxPusher 官网](https://wxpusher.zjiecode.com/?utm_source=claude-code&utm_medium=integration&utm_campaign=hook-check&utm_content=guide-home) 获取客户端，按[首次安装指南](README.md#首次安装)选择可信测试仓库的本地范围，仅在敏感配置框中填写自己的[个人推送令牌（SPT）](https://wxpusher.zjiecode.com/docs/spt.html?utm_source=claude-code&utm_medium=integration&utm_campaign=hook-check&utm_content=guide-spt#get)。已安装的用户直接检查现有范围，避免重复启用。

此后的正常权限等待可能实际发送提醒。下一次正常使用时遇到权限提示，等通知触发后，核对客户端固定短句及时间。消息列表已有记录而锁屏安静时，再检查系统通知权限和勿扰设置。确认有效后保留这一份配置即可。插件不会批准任何操作，请回到原终端核对命令和范围。

WxPusher 团队独立维护，AI 辅助编写和验证。仅使用合成输入和模拟应答，未连接 Claude Code 会话、发送真实推送或验证设备收件。
