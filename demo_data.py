"""demo_data.py — 界面预览用的示例数据。

只在 `hud_gui.pyw --preview` / `HUD_GUI_PREVIEW=1` 时使用，
不会影响真实设备探测、应用读取和启动流程；预览界面会明确标注。
"""


DEMO_DEVICE = {
    'name': 'iPad Pro',
    'model': 'iPad14,3',
    'os': '27.2',
    'build': '24B5089g',
    'udid': '00008110-DEMO-PREVIEW',
    'connection': 'USB',
}


DEMO_APPS = [
    {'bid': 'com.mojang.minecraftpe', 'name': 'Minecraft',
     'version': '1.21.120', 'game': True, 'path': ''},
    {'bid': 'com.gameloft.asphalt9', 'name': 'Asphalt 9',
     'version': '1.2542421', 'game': True, 'path': ''},
    {'bid': 'com.miHoYo.GenshinImpact', 'name': '原神',
     'version': '5.8.0', 'game': True, 'path': ''},
    {'bid': 'com.miHoYo.Nap', 'name': '绝区零',
     'version': '2.2.0', 'game': True, 'path': ''},
    {'bid': 'com.miHoYo.hkrpg', 'name': '崩坏：星穹铁道',
     'version': '4.0.0', 'game': True, 'path': ''},
    {'bid': 'com.tencent.tmgp.sgame', 'name': '王者荣耀',
     'version': '10.2.1', 'game': True, 'path': ''},
    {'bid': 'com.tencent.tmgp.pubgmhd', 'name': '和平精英',
     'version': '1.34.12', 'game': True, 'path': ''},
    {'bid': 'com.activision.callofduty.shooter', 'name': 'Call of Duty: Mobile',
     'version': '1.0.47', 'game': True, 'path': ''},
    {'bid': 'com.netease.party', 'name': '蛋仔派对',
     'version': '1.0.220', 'game': True, 'path': ''},
    {'bid': 'com.netease.mc', 'name': '我的世界（网易）',
     'version': '3.6.5', 'game': True, 'path': ''},
    {'bid': 'com.pwrd.yh.ios', 'name': '幻塔',
     'version': '4.2.5', 'game': True, 'path': ''},
    {'bid': 'com.rockstargames.gta3sa', 'name': 'GTA: San Andreas',
     'version': '2.10', 'game': True, 'path': ''},
    {'bid': 'com.deepseek.chat', 'name': 'DeepSeek',
     'version': '2.0.0', 'game': False, 'path': ''},
    {'bid': 'com.openai.chat', 'name': 'ChatGPT',
     'version': '1.2025.300', 'game': False, 'path': ''},
    {'bid': 'com.anthropic.claude', 'name': 'Claude',
     'version': '1.2025.300', 'game': False, 'path': ''},
    {'bid': 'com.microsoft.copilot', 'name': 'Copilot',
     'version': '30.0.0', 'game': False, 'path': ''},
    {'bid': 'com.tencent.xin', 'name': 'WeChat',
     'version': '8.0.62', 'game': False, 'path': ''},
    {'bid': 'com.alipay.iphoneclient', 'name': 'Alipay',
     'version': '10.7.0', 'game': False, 'path': ''},
    {'bid': 'com.bilibili.inter', 'name': 'bilibili',
     'version': '8.40.0', 'game': False, 'path': ''},
    {'bid': 'com.xingin.xhs', 'name': '小红书',
     'version': '8.30.0', 'game': False, 'path': ''},
    {'bid': 'com.taobao.taobao4iphone', 'name': '淘宝',
     'version': '10.40.0', 'game': False, 'path': ''},
    {'bid': 'md.obsidian', 'name': 'Obsidian',
     'version': '1.9.0', 'game': False, 'path': ''},
    {'bid': 'com.apple.Preferences', 'name': '设置',
     'version': '27.0', 'game': False, 'path': ''},
    {'bid': 'com.apple.DocumentsApp', 'name': '文件',
     'version': '1.0', 'game': False, 'path': ''},
]
