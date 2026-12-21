import json
import random
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Case Screen MVP", layout="centered")

# API Bağlantısı
client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
MODEL = "gemini-4-hydrogen"


# 1. DETERMINISTIK MATEMATIK MOTORU (Rakamlar her adayda degisir, hesap %100 kesin)
def generate_case():
    annual_volume = random.choice([800, 1000, 1200, 1500])
    unit_price = random.choice([1000, 1200, 1400, 1600])
    hike_pct = random.choice([0.05, 0.06, 0.07, 0.08])
    old_term, new_term = 30, 90
    fin_rate = random.choice([0.10, 0.12, 0.14])
    stock_days = random.choice([12, 14, 16])
    switch_weeks = 4

    new_price = round(unit_price * (1 + hike_pct), 2)
    old_spend = annual_volume * unit_price
    new_spend = annual_volume * new_price
    extra_cost = round(new_spend - old_spend, 2)

    delta_days = new_term - old_term
    freed_cash = round(new_spend * (delta_days / 365), 2)
    fin_gain = round(freed_cash * fin_rate, 2)
    net_impact = round(fin_gain - extra_cost, 2)  # Her zaman negatif (net zarar)
    factor = (delta_days / 365) * fin_rate
    breakeven_pct = round((factor / (1 - factor)) * 100, 2)

    return {
        "annual_volume": annual_volume,
        "unit_price": unit_price,
        "new_price": new_price,
        "hike_pct_label": int(hike_pct * 100),
        "old_term": old_term,
        "new_term": new_term,
        "fin_rate_label": int(fin_rate * 100),
        "stock_days": stock_days,
        "switch_weeks": switch_weeks,
        "extra_cost": extra_cost,
        "fin_gain": fin_gain,
        "net_impact": net_impact,
        "breakeven_pct": breakeven_pct,
    }


def call_llm_json(prompt):
    resp = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    return json.loads(resp.text)


# Oturum Durumu
if "case" not in st.session_state:
    st.session_state.case = generate_case()
    st.session_state.stage = "initial"  # initial -> followup -> done
    st.session_state.initial_answer = ""
    st.session_state.gap_analysis = None
    st.session_state.followup_q = None
    st.session_state.followup_answer = ""
    st.session_state.final_report = None

c = st.session_state.case

st.title("Procurement & Finance Case Assessment")
st.caption("Integrated Screening: English Nuance + Financial Math + Commercial Judgment")

# Vaka Ekrani
with st.container(border=True):
    st.markdown(f"""
**Subject:** Q3 Pricing Revision & Payment Terms Update – Raw Polymer Resin

Dear Procurement Team,  
Due to upstream cost pressures, we must revise our unit price from **€{c['unit_price']:,} to €{c['new_price']:,.0f}/ton (+{c['hike_pct_label']}%)** effective next Monday. To support your cash flow, we are willing to extend your payment term from **{c['old_term']} days to {c['new_term']} days**.

*Please note that the {c['new_term']}-day term is strictly subject to a 15% increase in quarterly order volume; failure to meet this threshold reverts all outstanding invoices to Cash in Advance.*

---
**Internal Note:** Annual volume is **{c['annual_volume']:,} tons**. Our annual EUR borrowing cost is **{c['fin_rate_label']}%**. We have **{c['stock_days']} days** of safety stock left and qualifying a new supplier takes **{c['switch_weeks']} weeks**.
""")

# ASAMA 1: ILK YANIT
if st.session_state.stage == "initial":
    st.subheader("Task (Max 180 words)")
    st.write("Write an English email to your CFO recommending whether to accept, reject, or counter this offer, backed by numbers and an immediate action plan.")
    ans = st.text_area("Your email to the CFO:", height=200)

    if st.button("Submit Response", type="primary"):
        if len(ans.strip().split()) < 15:
            st.warning("Please write a more complete response before submitting.")
        else:
            st.session_state.initial_answer = ans
            with st.spinner("Evaluating your response..."):
                # 1. LLM CAGRISI: GAP ANALYZER
                gap_prompt = f"""
You are a strict procurement & finance assessment engine.
Compare the candidate's answer against these EXACT ground-truth numbers (do NOT recalculate):
- Annual extra cost of hike: €{c['extra_cost']:,}
- Annual financing benefit of +60 days at {c['fin_rate_label']}%: €{c['fin_gain']:,}
- Net annual impact: €{c['net_impact']:,} (Net LOSS)
- Maximum rational price hike (breakeven): ~{c['breakeven_pct']}%
- Hidden English trap: 90-day term requires +15% quarterly volume, otherwise reverts to Cash in Advance.
- Operational risk: Only {c['stock_days']} days of stock left vs {c['switch_weeks']} weeks (28 days) to qualify a new supplier (factory shutdown risk unless bridge order / negotiation).

Candidate Answer:
\"\"\"{ans}\"\"\"

Evaluate 3 criteria strictly as "MET", "WEAK", or "MISSING":
1. financial_math: Did they prove the 60-day term benefit does not cover the {c['hike_pct_label']}% hike (or cite breakeven ~{c['breakeven_pct']}%)?
2. english_trap: Did they catch the 15% volume condition and Cash in Advance reversion risk?
3. operational_plan: Did they address the {c['stock_days']}-day stock vs {c['switch_weeks']}-week switching gap?

Return JSON:
{{
  "financial_math": "MET|WEAK|MISSING",
  "english_trap": "MET|WEAK|MISSING",
  "operational_plan": "MET|WEAK|MISSING",
  "biggest_gap": "financial_math|english_trap|operational_plan|NONE",
  "gap_reason": "1 concise sentence"
}}
"""
                gap = call_llm_json(gap_prompt)
                st.session_state.gap_analysis = gap

                # 2. LLM CAGRISI: TARGETED PROBER (Sadece eksik varsa sorar)
                if gap["biggest_gap"] != "NONE":
                    probe_prompt = f"""
You are the CFO replying briefly to the candidate's email.
The candidate failed or was weak on ONLY ONE specific criterion: {gap['biggest_gap']} ({gap['gap_reason']}).
Write ONE direct, practical follow-up question in English (maximum 2 sentences) probing ONLY that exact gap.
Do NOT reveal the exact answer. Do NOT introduce any new topic.
Return JSON: {{"question": "..."}}
"""
                    st.session_state.followup_q = call_llm_json(probe_prompt)["question"]
                    st.session_state.stage = "followup"
                else:
                    st.session_state.followup_q = None
                    st.session_state.stage = "score"
            st.rerun()

# ASAMA 2: DINAMIK TAKIP SORUSU
if st.session_state.stage == "followup":
    st.info(f"**CFO Follow-up Question:**\n\n{st.session_state.followup_q}")
    f_ans = st.text_area("Your follow-up response (Max 100 words):", height=140)

    if st.button("Submit Follow-up", type="primary"):
        if len(f_ans.strip().split()) < 5:
            st.warning("Please answer the follow-up question.")
        else:
            st.session_state.followup_answer = f_ans
            st.session_state.stage = "score"
            st.rerun()

# ASAMA 3: NIHAI PUANLAMA (FINAL SCORER)
if st.session_state.stage == "score":
    with st.spinner("Generating HR Scorecard..."):
        score_prompt = f"""
You are an objective HR hiring evaluator. Do NOT reward fluent English if the business logic or math is wrong.
Ground truth:
- Extra cost: €{c['extra_cost']:,} | Financing gain: €{c['fin_gain']:,} | Net loss: €{c['net_impact']:,} | Breakeven hike: ~{c['breakeven_pct']}%
- Trap: +15% volume requirement -> Cash in Advance penalty.
- Ops gap: {c['stock_days']} days stock vs {c['switch_weeks']} weeks switching time.

Initial Answer: \"\"\"{st.session_state.initial_answer}\"\"\"
Follow-up Question: \"\"\"{st.session_state.followup_q}\"\"\"
Follow-up Answer: \"\"\"{st.session_state.followup_answer}\"\"\"

Score each dimension 0-100 independently and decide: GREEN (Interview), YELLOW (Review), or RED (Reject).
Return JSON:
{{
  "decision": "GREEN|YELLOW|RED",
  "english_score": 0,
  "analytical_score": 0,
  "technical_score": 0,
  "hr_summary_bullets": ["bullet 1 (Turkish)", "bullet 2 (Turkish)", "bullet 3 (Turkish)"]
}}
"""
        st.session_state.final_report = call_llm_json(score_prompt)
        st.session_state.stage = "done"
    st.rerun()

# IK KARNESI (Test/Kalibrasyon Gorunumu)
if st.session_state.stage == "done":
    r = st.session_state.final_report
    st.success("Assessment Completed! (Aşağıdaki bölüm normalde sadece İK panelinde görünür)")

    badge = {"GREEN": "🟢 MÜLAKATA ÇAĞIR", "YELLOW": "🟡 İNCELE", "RED": "🔴 ELE"}
    st.subheader(f"Karar: {badge.get(r['decision'], r['decision'])}")

    col1, col2, col3 = st.columns(3)
    col1.metric("İngilizce", f"{r['english_score']}/100")
    col2.metric("Analitik / Sayısal", f"{r['analytical_score']}/100")
    col3.metric("Teknik / Ticari", f"{r['technical_score']}/100")

    st.markdown("**İK Özet Gerekçesi:**")
    for b in r["hr_summary_bullets"]:
        st.markdown(f"- {b}")

    with st.expander("Arka Plan Doğru Rakamları (Kalibrasyon İçin)"):
        st.write(c)

    if st.button("Yeni Rastgele Aday İle Tekrar Dene"):
        st.session_state.clear()
        st.rerun()
