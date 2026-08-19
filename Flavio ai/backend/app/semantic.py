SEMANTIC_MAP = {

    # CUACA
    "panas": [
        "es", "es teh", "es jeruk", "jus",
        "minuman", "boba", "kopi dingin"
    ],

    "terik": [
        "es", "jus", "minuman", "es teh"
    ],

    "gerah": [
        "es", "jus", "es teh", "minuman"
    ],

    "dingin": [
        "bakso", "soto", "sop", "mie kuah",
        "wedang", "kopi panas", "teh panas"
    ],

    "hujan": [
        "bakso", "soto", "sop",
        "mie", "wedang", "kopi panas"
    ],

    # KONDISI TUBUH
    "haus": [
        "es", "jus", "teh", "kopi",
        "minuman", "boba"
    ],

    "ngantuk": [
        "kopi", "espresso",
        "americano", "cappuccino"
    ],

    "capek": [
        "kopi", "teh", "minuman",
        "nasi", "ayam"
    ],

    "lapar": [
        "nasi", "ayam", "mie",
        "bakso", "sate"
    ],

    "kenyang": [
        "es", "jus", "dessert"
    ],

    # SELERA RASA
    "pedas": [
        "geprek", "seblak",
        "ayam geprek", "rica",
        "sambal"
    ],

    "manis": [
        "martabak", "dessert",
        "es krim", "coklat"
    ],

    "gurih": [
        "ayam", "nasi goreng",
        "bakso", "mie ayam"
    ],

    "asin": [
        "mie ayam", "bakso",
        "ayam", "seafood"
    ],

    # WAKTU MAKAN
    "sarapan": [
        "bubur", "roti",
        "lontong", "nasi kuning"
    ],

    "pagi": [
        "bubur", "roti",
        "kopi", "teh"
    ],

    "siang": [
        "nasi", "ayam",
        "bakso", "mie"
    ],

    "malam": [
        "bakso", "sate",
        "mie", "nasi goreng"
    ],

    # JENIS MAKANAN
    "berkuah": [
        "bakso", "soto",
        "sop", "mie kuah"
    ],

    "hangat": [
        "bakso", "soto",
        "kopi panas", "teh panas"
    ],

    "segar": [
        "jus", "es jeruk",
        "salad", "buah"
    ],

    "renyah": [
        "ayam goreng",
        "kentang", "crispy"
    ],

    # KESEHATAN
    "diet": [
        "salad", "buah",
        "jus", "sayur"
    ],

    "sehat": [
        "salad", "buah",
        "jus", "sayur"
    ],

    "vitamin": [
        "buah", "jus",
        "jeruk"
    ],

    # SUASANA
    "nongkrong": [
        "kopi", "cappuccino",
        "americano", "dessert"
    ],

    "santai": [
        "kopi", "teh",
        "dessert"
    ],

    "kerja": [
        "kopi", "americano",
        "espresso"
    ],

    "belajar": [
        "kopi", "teh",
        "cappuccino"
    ],

    # HEMAT
    "murah": [
        "bakso", "mie ayam",
        "nasi goreng"
    ],

    "hemat": [
        "bakso", "mie ayam",
        "ayam"
    ],

    # KEINGINAN USER
    "makanan": [
        "nasi", "ayam",
        "bakso", "mie"
    ],

    "minuman": [
        "es", "jus",
        "kopi", "teh"
    ],

    "cemilan": [
        "martabak", "roti",
        "dessert"
    ],

    "snack": [
        "martabak", "roti",
        "dessert"
    ],

    # TRADISIONAL
    "jawa": [
        "soto", "gudeg",
        "pecel"
    ],

    "indonesia": [
        "sate", "bakso",
        "soto", "ayam"
    ],

    # RANDOM CASE YANG SERING DIPAKAI
    "galau": [
        "es krim", "martabak",
        "coklat"
    ],

    "badmood": [
        "martabak",
        "es krim", "dessert"
    ],

    "happy": [
        "martabak",
        "dessert", "es krim"
    ]
}
def semantic_search(query: str):
    query = query.lower()

    for keyword, related in SEMANTIC_MAP.items():

        if keyword in query:
            return related

    return []