# 固件打包与验证

**简体中文** · [English](README.en.md) · [项目首页](../README.md)

原厂 CyberBrick RC 主板请先用 [USB 刷机页](https://casatift.github.io/Orbit128/) 安装。已使用 Orbit Lite 公开版的设备可在「设备」页上传 OTA 包。

## 本地构建

在仓库根目录运行以下命令。版本号取自 `firmware/build.txt`，例如 `020180` 代表 2.1.80。

```sh
node build.mjs
python tests/test_ota.py
python tests/test_network.py
python tests/test_portal.py
```

第一步生成离线刷机页 `docs/index.html` 和配套的 `.dealer` 文件。第二步核对两种打包方法的输出，并模拟升级、重刷、降级以及损坏文件的处理。测试无需连接主板。

只需生成应用更新包时，运行 `python firmware/pack_update.py ../custom.dealer`。上传前请确认来源可信，设备空闲且已锁定。升级期间保持供电，重启后在「设备」页核对版本。

## 模拟检查

以下测试无需连接主板，覆盖首次启动、按钮与休眠、两种舵机映射、1 至 6 人发牌、速度换算和预设迁移。最后两项为可选浏览器测试，需 Chrome 和 Playwright。

```sh
python tests/test_defaults.py
python tests/test_drive.py
python tests/test_players.py
python tests/test_by_seat.py
python tests/test_voltage.py
python tests/test_presets.py
python tests/test_portal.py
python tests/test_language.py
python tests/test_mobile.py
```
