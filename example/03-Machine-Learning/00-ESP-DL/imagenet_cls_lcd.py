# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0

"""Display the top ImageNet classification for the camera image.

Copy the compatible MobileNetV2 model to MODEL before running. Point the
camera at one prominent object; this classifier does not produce boxes.
"""

import display
import espdl
import image
import sensor
import time


MODEL = "/flash/imagenet_cls_mobilenetv2_s8_v1.espdl"
# Keep displaying fresh camera frames between classifications. Inference itself
# still blocks the MicroPython VM until it finishes.
CLASSIFY_INTERVAL_MS = 2000

# ImageNet labels not listed here are displayed in English.
LABELS_ZH = {
    "monitor": "显示器", "screen": "屏幕", "television": "电视机", "web_site": "网页",
    "laptop": "笔记本电脑", "desktop_computer": "台式电脑", "keyboard": "键盘",
    "computer_keyboard": "键盘", "mouse": "鼠标", "computer_mouse": "鼠标",
    "cellular_telephone": "手机", "cell_phone": "手机", "telephone": "电话",
    "microphone": "麦克风", "remote_control": "遥控器", "loudspeaker": "扬声器", "modem": "调制解调器",
    "syringe": "注射器", "pill_bottle": "药瓶", "water_bottle": "水瓶",
    "pop_bottle": "饮料瓶", "beer_bottle": "啤酒瓶", "wine_bottle": "葡萄酒瓶",
    "bottle": "瓶子", "perfume": "香水瓶", "hand_blower": "吹风机",
    "hair_dryer": "吹风机", "toilet_tissue": "卫生纸", "paper_towel": "纸巾",
    "coffee_mug": "咖啡杯", "cup": "杯子", "goblet": "高脚杯", "water_jug": "水壶",
    "teapot": "茶壶", "espresso_maker": "咖啡机", "electric_kettle": "电水壶",
    "bowl": "碗", "plate": "盘子", "fork": "叉子", "spoon": "勺子", "knife": "刀",
    "apple": "苹果", "banana": "香蕉", "orange": "橙子", "lemon": "柠檬",
    "pineapple": "菠萝", "strawberry": "草莓", "cucumber": "黄瓜", "broccoli": "西兰花",
    "pizza": "披萨", "cheeseburger": "汉堡", "hotdog": "热狗", "ice_cream": "冰淇淋",
    "cat": "猫", "tabby": "虎斑猫", "tiger_cat": "虎斑猫", "Egyptian_cat": "埃及猫",
    "Persian_cat": "波斯猫", "dog": "狗", "golden_retriever": "金毛犬", "Labrador_retriever": "拉布拉多犬",
    "pug": "哈巴狗", "Chihuahua": "吉娃娃", "Italian_greyhound": "意大利灵缇犬",
    "tiger": "老虎", "lion": "狮子", "panda": "熊猫", "giant_panda": "大熊猫",
    "elephant": "大象", "African_elephant": "非洲象", "zebra": "斑马", "giraffe": "长颈鹿",
    "backpack": "背包", "umbrella": "雨伞", "purse": "钱包", "wallet": "钱包",
    "sunglasses": "太阳镜", "sunglass": "太阳镜", "watch": "手表", "analog_clock": "时钟",
    "book": "书", "book_jacket": "书封面", "notebook": "笔记本", "pencil_box": "铅笔盒",
    "ballpoint": "圆珠笔", "scissors": "剪刀", "broom": "扫帚", "mop": "拖把",
    "chair": "椅子", "rocking_chair": "摇椅", "desk": "书桌", "dining_table": "餐桌",
    "sofa": "沙发", "studio_couch": "沙发", "bed": "床", "refrigerator": "冰箱",
    "microwave": "微波炉", "washing_machine": "洗衣机", "electric_fan": "电风扇",
    "car": "汽车", "sports_car": "跑车", "bicycle": "自行车", "mountain_bike": "山地自行车",
    "motorcycle": "摩托车", "bus": "公共汽车", "airliner": "客机", "train": "火车",
}

lcd = None
classifier = None
try:
    # Reserve the large model before camera and display allocations fragment PSRAM.
    classifier = espdl.ImageNetCls(MODEL, topk=1, score=0.0)
    lcd = display.Display(backlight=100)
    sensor.reset()
    sensor.set_pixformat(sensor.RGB565)
    sensor.set_framesize(sensor.QVGA)
    sensor.skip_frames(time=1000)
    # Match the screen aspect ratio so the camera preview has a separate
    # black information area above it instead of drawing over the image.
    canvas_width = sensor.width() // 2
    canvas_height = (canvas_width * lcd.height() + lcd.width() - 1) // lcd.width()
    preview_height = sensor.height() // 2
    canvas_height = max(canvas_height, preview_height + 140)
    canvas = image.Image(canvas_width, canvas_height, image.RGB565)
    canvas.clear()
    preview_y = (canvas_height - preview_height) // 2
    frame_no = 0
    next_classify = time.ticks_ms()
    label = ""
    score = 0.0
    elapsed = 0
    while True:
        frame = sensor.snapshot()
        if time.ticks_diff(time.ticks_ms(), next_classify) >= 0:
            start = time.ticks_ms()
            results = classifier.classify(frame)
            elapsed = time.ticks_diff(time.ticks_ms(), start)
            next_classify = time.ticks_add(time.ticks_ms(), CLASSIFY_INTERVAL_MS)
            if results:
                label, score = results[0]
                print("CLASS", label, score, "ms", elapsed)
            else:
                label = ""
        frame_no += 1
        canvas.draw_rectangle(0, 0, canvas_width, preview_y, color=(0, 0, 0), fill=True)
        canvas.draw_rectangle(0, preview_y + preview_height, canvas_width,
                              canvas_height - preview_y - preview_height,
                              color=(0, 0, 0), fill=True)
        canvas.draw_image(frame, 0, preview_y, x_scale=0.5, y_scale=0.5)
        canvas.draw_string(2, preview_y + preview_height + 4,
                           "CLS #%d %dms" % (frame_no, elapsed), color=(0, 255, 0))
        if label:
            chinese = LABELS_ZH.get(label, "")
            if chinese:
                canvas.draw_string_utf8(2, 2, chinese[:7], color=(0, 255, 0))
            else:
                canvas.draw_string(2, 8, label[:23], color=(0, 255, 0))
            canvas.draw_string(2, 45, "%.2f" % score, color=(0, 255, 0))
        lcd.write(canvas, fit=True)
        frame.flush()
finally:
    if classifier is not None:
        classifier.deinit()
    sensor.shutdown()
    if lcd is not None:
        lcd.deinit()
