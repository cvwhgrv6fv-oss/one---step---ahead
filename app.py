import streamlit as st
import pandas as pd
from google import genai

# Бет баптаулары
st.set_page_config(page_title="One Step Ahead - ЖИ Жылутехника", layout="wide")

st.title("🏗️ One Step Ahead — Жылутехникалық есептеу ЖИ-көмекшісі")
st.markdown("Құрылыс материалдарының жылу өткізгіштігін, жылу кедергісін және шығынын есептеу жүйесі.")

# Бүйірлік панель: API кілт және ғимарат параметрлері
with st.sidebar:
    st.header("⚙️ Баптаулар")
    api_key = st.secrets.get("GEMINI_API_KEY") or st.text_input("Gemini API кілтін енгізіңіз:", type="password")
    st.info("API кілтті Google AI Studio сайтынан тегін алуға болады.")
    
    st.header("📍 Ғимарат параметрлері")
    city = st.selectbox("Аймақ (Қала):", ["Алматы (R_талап = 3.2)", "Астана (R_талап = 3.8)", "Шымкент (R_талап = 2.6)"])
    r_req = float(city.split("= ")[1].replace(")", ""))
    
    area = st.number_input("Қабырға ауданы (м²):", min_value=1.0, value=100.0, step=5.0)

# Материалдар базасы (ҚР ҚН / СНиП деректері негізінде)
materials_db = {
    "Күйдірілген кірпіш (Қызыл)": {"lambda": 0.56, "unit": "м³"},
    "Газобетон блогы (D500)": {"lambda": 0.14, "unit": "м³"},
    "Минералды мақта (Жылытқыш)": {"lambda": 0.041, "unit": "м³"},
    "Пеноплекс (ЭППС)": {"lambda": 0.032, "unit": "м³"},
    "Цемент-құм сылағы": {"lambda": 0.76, "unit": "м³"},
    "Гипсокартон (ГКЛ)": {"lambda": 0.15, "unit": "м³"}
}

st.subheader("1. Қабырға қабаттарын таңдаңыз")

# Пайдаланушыға 3 қабатқа дейін таңдау мүмкіндігі
layers = []
cols = st.columns(3)

default_mats = ["Күйдірілген кірпіш (Қызыл)", "Минералды мақта (Жылытқыш)", "Цемент-құм сылағы"]
default_thick = [250, 100, 20]

for i in range(3):
    with cols[i]:
        st.markdown(f"**{i+1}-қабат**")
        mat = st.selectbox(f"Материал ({i+1}):", list(materials_db.keys()), index=list(materials_db.keys()).index(default_mats[i]), key=f"mat_{i}")
        thick_mm = st.number_input(f"Қалыңдығы, мм ({i+1}):", min_value=0, max_value=1000, value=default_thick[i], step=10, key=f"thick_{i}")
        if thick_mm > 0:
            layers.append({"name": mat, "thickness_mm": thick_mm, "lambda": materials_db[mat]["lambda"]})

# Есептеу батырмасы
if st.button("🚀 Есептеу және ЖИ талдауын алу", type="primary"):
    if not layers:
        st.warning("Кем дегенде бір қабаттың қалыңдығын 0-ден үлкен етіп енгізіңіз.")
    else:
        # 1. Сандық есептеулер (Python модулі)
        r_si = 0.115  # Ішкі беттің жылу беру кедергісі (1 / 8.7)
        r_se = 0.043  # Сыртқы беттің жылу беру кедергісі (1 / 23)
        
        results_data = []
        r_layers_total = 0.0
        
        for layer in layers:
            d_m = layer["thickness_mm"] / 1000.0  # метрге айналдыру
            r_val = d_m / layer["lambda"]         # R = d / lambda
            volume = area * d_m                   # Материал көлемі (м³)
            r_layers_total += r_val
            
            results_data.append({
                "Материал": layer["name"],
                "Қалыңдығы (мм)": layer["thickness_mm"],
                "λ (Вт/м·°C)": layer["lambda"],
                "Жылу кедергісі R (м²·°C/Вт)": round(r_val, 3),
                "Қажетті көлем (м³)": round(volume, 2)
            })
            
        r_total = round(r_si + r_layers_total + r_se, 3)
        u_value = round(1 / r_total, 3) if r_total > 0 else 0
        status = "✅ Нормативке сәйкес келеді" if r_total >= r_req else "❌ Жылу кедергісі жеткіліксіз"

        # Нәтижені көрсету
        st.subheader("2. Есептеу нәтижелері мен материал шығыны")
        df = pd.DataFrame(results_data)
        st.dataframe(df, use_container_width=True)
        
        m1, m2, m3 = st.columns(3)
        m1.metric("Жалпы жылу кедергісі (R₀)", f"{r_total} м²·°C/Вт", delta=f"Норма: {r_req}")
        m2.metric("Жылу беру коэффициенті (U)", f"{u_value} Вт/м²·°C")
        m3.metric("Нормативтік сәйкестік", status)

        # 2. ЖИ-көмекші модулі (2-БН жүйелік нұсқаулығы бойынша)
        st.subheader("3. 🤖 ЖИ-көмекшінің қорытындысы мен ұсыныстары")
        if not api_key:
            st.error("ЖИ талдауын көру үшін сол жақ панельге Gemini API кілтін енгізіңіз!")
        else:
            try:
                client = genai.Client(api_key=api_key)
                prompt = f"""
                Сен құрылыс жылутехникасы бойынша көмекшісің. Тек жүйе берген материал сипаттамаларына, есептелген сандық нәтижелерге және берілген нормативтік деректерге сүйен. Сандық есептеу мәндерін ойдан шығарма және есептеу модулінен келген нәтижені өзгертпе.
                
                Берілген деректер:
                - Аймақ және талап етілетін кедергі: {city}
                - Қабырға ауданы: {area} м²
                - Таңдалған қабаттар мен шығындар: {results_data}
                - Есептелген жалпы жылу кедергісі (R₀): {r_total} м²·°C/Вт
                - Жылу беру коэффициенті (U): {u_value} Вт/м²·°C
                - Қорытынды статус: {status}
                
                Міндетің:
                1. Осы есептеу нәтижесін қарапайым әрі кәсіби түрде түсіндір.
                2. Егер жылу кедергісі жеткіліксіз болса, қай қабаттың қалыңдығын арттыру немесе қандай балама материал (мысалы, Пеноплекс λ=0.032) қолдану тиімді екенін салыстырып ұсын.
                3. Жауапты қазақ тілінде, түсінікті және ретімен бер.
                """
                with st.spinner("ЖИ нәтижені талдап жатыр..."):
                    response = client.models.generate_content(
                        model="gemini-3.5-flash-lite",
                        contents=prompt
                    )
                    st.markdown(response.text)
            except Exception as e:
                st.error(f"ЖИ қосылу қатесі: {e}")
