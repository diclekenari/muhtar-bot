ANKET = {
    "title": "Mahalle Kahvesi Kişilik Testi",
    "description": "Muhtarlık tarafından hazırlanan ilk resmi yoklama. Bakalım mahallenin en ılık ismi kim çıkacak!",
    "start": "s1",
    "nodes": {
        "s1": {
            "text": "1️⃣ Pazar sabahı uyandın, ilk işin ne olur?",
            "options": [
                ("Çay demler, balkonda mahalle dedikodusu keserim", "s2_cay", "cayci"),
                ("Avokadolu tostumu yer, pilatese geçerim", "s2_ilik", "ilik"),
                ("Öğlene kadar uyur, uyanınca telefona bakarım", "s2_cay", "tembel")
            ]
        },
        "s2_cay": {
            "text": "2️⃣ Kahvede yan masadan biri sana ters ters baktı. Ne yaparsın?",
            "options": [
                ("Hayırdır birader der, masaya yürürüm", "son", "delikanli"),
                ("Görmezden gelir, çayımı yudumlarım", "son", "sakin")
            ]
        },
        "s2_ilik": {
            "text": "2️⃣ Dışarıda hafif yağmur çiseliyor, buluşmaya gideceksin. Ne yaparsın?",
            "options": [
                ("Saçım bozulur diye iptal ederim", "son", "ilik"),
                ("Kapüşonu çeker çıkarım", "son", "sakin")
            ]
        }
    }
}

def analiz_et(katilimcilar):
    iliklar = []
    delikanlilar = []
    digerleri = []

    for uid, data in katilimcilar.items():
        isim = data["name"]
        tags = data["tags"]
        if "ilik" in tags:
            iliklar.append(isim)
        elif "delikanli" in tags:
            delikanlilar.append(isim)
        else:
            digerleri.append(isim)

    yorum = "📜 **MUHTARLIK RESMİ FİŞLEME RAPORU**\n\n"

    if iliklar:
        isimler = ", ".join(iliklar)
        yorum += f"🌸 **Ilıklar Koalisyonu:** {isimler}\n_Biraz yanına yoğurt yiyenler ve saçım bozulurcular yine bir arada toplanmış!_\n\n"

    if delikanlilar:
        isimler = ", ".join(delikanlilar)
        yorum += f"🪓 **Mahallenin Ağır Abileri:** {isimler}\n_Masaya yumruğu vurup çay ocağını haraca bağlayan tayfa._\n\n"

    if digerleri:
        isimler = ", ".join(digerleri)
        yorum += f"😐 **Suya Sabuna Dokunmayanlar:** {isimler}\n_Ne şiş yansın ne kebap diyen tarafsız bölge sakinleri._\n\n"

    return yorum
