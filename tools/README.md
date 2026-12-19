# 固件打包与验证

**简体中文** · [English](README.en.md) · [项目首页](../README.md)

原厂 CyberBrick RC 主板请先用 [USB 刷机页](https://casatift.github.io/Orbit128/) 安装。已使用 Orbit Lite 公开版的设备可在「设备」页上传 OTA 包。

## 本地构建

在仓库根目录运行以下命令。版本号取自 `firmware/build.txt`，例如 `020142` 代表 2.1.42。

```sh
node build.mjs
python tests/test_ota.py
```

第一步生成离线刷机页 `docs/index.html` 和配套的 `.dealer` 文件。第二步核对两种打包方法的输出，并模拟升级、重刷、降级以及损坏文件的处理。测试无需连接主板。

只需生成应用更新包时，运行 `python firmware/pack_update.py ../custom.dealer`。上传前请确认来源可信，设备空闲且已锁定。升级期间保持供电，重启后在「设备」页核对版本。
