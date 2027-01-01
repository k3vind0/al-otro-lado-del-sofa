class_name Palette
extends RefCounted

# Warm light palette
const HONEY: Color = Color("#F2B866")
const TERRACOTTA: Color = Color("#C9714E")
const CREAM_PAPER: Color = Color("#F7EFE0")
const SOLAR_OCHRE: Color = Color("#E8A838")
const LAMP_YELLOW: Color = Color("#FFE18C")

# Soft indigo shadow palette (never pure #000000 black)
const SOFT_INDIGO: Color = Color("#3E4670")
const LAVENDER_GRAY: Color = Color("#7E829E")
const NIGHT_WALL: Color = Color("#4D557D")

# Craft materials & props
const KRAFT: Color = Color("#B98E62")
const KRAFT_DARK: Color = Color("#8C6542")
const WOOD_PINZA: Color = Color("#C79A6B")
const BOOK_TEAL: Color = Color("#4F7A82")
const BOOK_PLUM: Color = Color("#7F5A78")
const BOOK_OCHRE: Color = Color("#C99646")

# Characters, cutouts & effects
const PINTA_CORAL: Color = Color("#E2695A")
const CLIP_SKY: Color = Color("#6FAED1")
const STICKER_BORDER: Color = Color("#FFFDF7")
const WATERCOLOR_TRAIL: Color = Color("#5CC4B8")
const SUN_GOLD: Color = Color("#FFD95A")
const CALMED_MINT: Color = Color("#96D6A8")


static func all_colors() -> Array[Color]:
	return [
		HONEY,
		TERRACOTTA,
		CREAM_PAPER,
		SOLAR_OCHRE,
		LAMP_YELLOW,
		SOFT_INDIGO,
		LAVENDER_GRAY,
		NIGHT_WALL,
		KRAFT,
		KRAFT_DARK,
		WOOD_PINZA,
		BOOK_TEAL,
		BOOK_PLUM,
		BOOK_OCHRE,
		PINTA_CORAL,
		CLIP_SKY,
		STICKER_BORDER,
		WATERCOLOR_TRAIL,
		SUN_GOLD,
		CALMED_MINT,
	]
