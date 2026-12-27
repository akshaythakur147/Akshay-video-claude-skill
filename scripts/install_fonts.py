"""Download the open-licence (OFL) fonts the skill uses into <out>/03_Project_Assets/graphics/fonts.
libass reads them from there, so nothing needs to be installed system-wide. Env: VLOG_SRC."""
import os, urllib.request
SRC = os.environ["VLOG_SRC"]; D = os.path.join(SRC, os.environ.get("VLOG_OUT", "YouTube_Vlog_Final"), "03_Project_Assets", "graphics", "fonts")
os.makedirs(D, exist_ok=True)
B = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONTS = ["anton/Anton-Regular.ttf", "poppins/Poppins-Bold.ttf", "poppins/Poppins-ExtraBold.ttf", "playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
         "greatvibes/GreatVibes-Regular.ttf", "mukta/Mukta-ExtraBold.ttf", "hind/Hind-Bold.ttf", "khand/Khand-Bold.ttf",
         "yatraone/YatraOne-Regular.ttf", "kalam/Kalam-Bold.ttf", "rozhaone/RozhaOne-Regular.ttf",
         "tirodevanagarihindi/TiroDevanagariHindi-Regular.ttf", "amita/Amita-Bold.ttf", "anton/OFL.txt"]
for f in FONTS:
    out = os.path.join(D, os.path.basename(f).replace("%5B", "[").replace("%5D", "]"))
    if f.endswith("OFL.txt"): out = os.path.join(D, "OFL_licence.txt")
    if os.path.exists(out): continue
    try: urllib.request.urlretrieve(B + f, out); print("ok", os.path.basename(out))
    except Exception as e: print("FAILED", f, e)
print("fonts in", D)
