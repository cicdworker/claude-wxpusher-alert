# WxPusher permission reminders

When Claude Code emits a permission-prompt notification, this plugin tries to send a fixed Chinese message to your personal WxPusher inbox. It never answers the request. Review permissions in your own terminal. It ignores idle and Stop events.

Use a trusted local repository on macOS or Linux with Python 3.9+ at `/usr/bin/python3`. Review the [installation guide](https://github.com/cicdworker/claude-wxpusher-alert/tree/v0.1.0) before enabling the plugin. Get your SPT from Me → SPT in the [WxPusher app](https://wxpusher.zjiecode.com/). Enter it only in the plugin’s masked configuration. Check your inbox when you next encounter a pending prompt. Keep the plugin enabled for future notifications or disable it in Installed to pause.

The process receives hook input and a sensitive environment option. Only your SPT, fixed message and text type are sent. The reminder reveals approximate activity time. No session text, command, path or identifier is included. Tested with mocked networking, not a live account.

WxPusher 团队独立维护，AI 辅助开发与测试。权限仍需由你回终端核对。此插件未获官方目录收录。
