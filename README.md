# Factorio 多版本自适配开服工具（已适配 2.1.28）

工具版本：**v1.4.1**。修复使用 Lua 指令后“成就标记找到 0 处”的问题。

Windows 图形化专用服务器管理器，同时支持：

- Factorio 2.0.77 正式版（build 84539）
- Factorio 2.1.14 测试版（build 87180）
- Factorio 2.1.16 测试版（build 87294）
- Factorio 2.1.17 测试版（build 87315）
- Factorio 2.1.23 稳定版
- Factorio 2.1.28（build 88205；已验证 Steam experimental 分支，含太空时代）

历史发行版保留 **Factorio 2.1.23 稳定版专用包**。该专用包只允许选择
2.1.23 的 `factorio.exe`，可避免误用旧版游戏启动新存档。

## 使用

1. 双击 `FactorioServerManager`。
2. 选择服务器存档、模组目录并填写服务器设置。
3. 使用内网穿透时关闭“局域网内可发现”，隧道协议选择 UDP。
4. 点击“启动服务器”。
5. 本机客户端通过 `127.0.0.1:34197` 加入。

工具会在选择游戏和启动服务器前读取 `factorio.exe --version`。选择哪个版本
的 EXE，就使用哪个版本启动服务器；其他版本会被拒绝。配置、日志、锁文件和
服务端写入数据保存在本项目的 `runtime` 目录，不会与图形客户端争用
`%APPDATA%\Factorio\.lock`。

## 自动检测

首次启动且没有 `profile.json` 时，工具会检查 Steam 注册表、Steam 主库、
`libraryfolders.vdf` 中的其他 Steam 库，以及常见独立安装位置，并只采用版本
确实为 2.0.77、2.1.14、2.1.16、2.1.17、2.1.23 或 2.1.28 的 `factorio.exe`。发现多个受支持版本时
自动检测优先选择 2.1.28；已有配置明确选择的受支持版本会保留，用户可通过“浏览”改选其他受支持版本。存档与模组目录使用当前用户的：

- 存档：`%APPDATA%\Factorio\saves`
- 模组：`%APPDATA%\Factorio\mods`

顶部“自动检测”按钮可随时重新执行。找不到游戏时仍可使用“浏览”手动选择。
便携发行包不包含开发电脑的 `profile.json`；用户保存设置后才会在 EXE 旁生成。

令牌、游戏密码和 RCON 密码不会写入 `profile.json`；服务器退出后，运行时
设置中的令牌和游戏密码会被清空。

停止服务器时，工具会发送 RCON `/server-save`，等待存档更新时间变化并
通过 ZIP 完整性检查后，再结束专用服务器进程。此流程用于规避 2.1.x
Windows 测试版处理远程 `/quit` 时可能触发的崩溃。

## 太空时代与实验分支

工具直接使用所选游戏安装目录中的本体和 DLC 文件，不下载或分发游戏。
要开设太空时代服务器，请先用拥有本体与 DLC 的 Steam 账号完成安装，
在游戏“模组”菜单启用 Space Age，并保存地图；开服时选择该存档及相同模组目录。
2.1.28 的官方依赖包含 elevated-rails、quality 和 recycler，请保持与存档一致。
本体服务器也受支持，不强制启用 DLC。联机客户端需要相同游戏版本和模组。

本机 Windows 2.1.28 的 `--version` 返回码为 1 时，只要输出完整有效的版本号，
工具仍可识别；无版本输出、无效版本号或其他错误退出码会被拒绝。

## 成就标记修复

v1.4.1 保留会随指令使用变化的确认时间字段，不再要求该字段全为 `FF`。
修复只清除控制台命令与编辑器两个标记，保留第三状态字段、时间数据和 ZIP 注释。
遇到无法识别或定位不唯一的格式仍会拒绝写入；成功前会创建原存档备份。

服务器停止后，可点击“清除成就标记”，将所选 Factorio 2.1.x 存档中的
控制台命令与编辑器标记清零。工具会先在存档目录创建带时间戳的备份，
通过 ZIP 完整性校验后再原子替换原文件。修复时不要让其他 Factorio 进程
同时保存该存档；再次使用 `/c` 或 `/editor` 后需要重新执行此操作。

## 在线玩家快捷指令

服务器启动并进入游戏后，“快捷指令”页会通过内部 RCON 与普通管理指令
`/players online` 自动读取在线玩家，该刷新操作不影响成就。快捷指令以“目标玩家名”输入框为准；可手动输入完整名称，也可点击在线玩家自动填入。随后可给予物品、开关作弊模式、恢复生命、传送到出生点、
清空背包或按半径清除敌人。自定义 Lua 输入框会自动添加 `/sc`，并提供指向
所选玩家的局部变量 `player`。

执行快捷指令使用 `/sc`，会设置存档的控制台命令成就标记；停服并保存后可
使用顶部“清除成就标记”按钮处理。

## 测试

```powershell
python -m unittest discover -s tests -v
python -m py_compile factorio_server_manager\app.py factorio_server_manager\core.py factorio_server_manager\shortcuts.py
```

### 本机集成验证

以下命令分别创建临时本体和太空时代地图，验证启动、RCON 在线玩家查询、
保存完成与 ZIP 完整性。游戏与 RCON 仅绑定本机回环地址，不读取或修改个人存档。
必须已安装太空时代及其官方依赖。

```powershell
python -m tests.local_smoke --factorio-exe "D:\steam\steamapps\common\Factorio\bin\x64\factorio.exe"
```

### 构建 Windows 便携包

安装 PyInstaller 后运行 `powershell -ExecutionPolicy Bypass -File .\build-portable.ps1`。
EXE、ZIP 与 SHA-256 校验文件生成到 `dist`，不包含本机配置、密码、游戏和存档。

### 成就标记集成验证

```powershell
python -m tests.achievement_smoke --factorio-exe "D:\steam\steamapps\common\Factorio\bin\x64\factorio.exe"
```

测试创建临时本体和太空时代地图，执行 Lua 指令、保存、修复，并重新由游戏加载和保存。
也可传入 `--source-save` 与 `--mods-directory` 验证现有地图的副本，不修改源存档。
