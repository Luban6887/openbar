from PIL import Image, ImageGrab

img = ImageGrab.grab()
w, h = img.size
print("screen", w, h)
crop = img.crop((max(0, w - 720), max(0, h - 760), w, h))
crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
crop.save("screenshot.png")
print("saved screenshot.png", crop.size)
