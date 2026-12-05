from PIL import Image, ImageDraw

size = 256
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

draw.rounded_rectangle(
    [8, 8, size - 8, size - 8],
    radius=48,
    fill=(255, 255, 255, 255),
    outline=(220, 220, 220, 255),
    width=4,
)

pointer_points = [
    (78, 52),
    (78, 196),
    (114, 162),
    (140, 212),
    (162, 200),
    (136, 150),
    (184, 150),
]
draw.polygon(pointer_points, fill=(229, 57, 53, 255))

img.save(
    "app.ico",
    format="ICO",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print("已生成 app.ico")