import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
EXCEL_PATH = BASE_DIR / "chatbot-conversations-20261215-154157.xlsx"

xls = pd.ExcelFile(EXCEL_PATH)
print("Sheets:", xls.sheet_names)

conv = pd.read_excel(EXCEL_PATH, sheet_name="Conversations")
msg = pd.read_excel(EXCEL_PATH, sheet_name="Messages")

conv["created_at_dt"] = pd.to_datetime(conv["created_at"])
msg["created_at_dt"] = pd.to_datetime(msg["created_at"])

synth_ids = set(conv[conv["created_at_dt"] < "2026-12-01"]["conversation_id"])
s_conv = conv[conv["conversation_id"].isin(synth_ids)].copy()
s_msg = msg[msg["conversation_id"].isin(synth_ids)].copy()

s_conv["is_anonymous"] = (
    s_conv["user_id"].isna()
    & s_conv["external_user_id"].isna()
    & s_conv["username"].isna()
)
s_msg = s_msg.merge(
    s_conv[["conversation_id", "is_anonymous", "message_count", "status"]],
    on="conversation_id",
    how="left",
)

print(
    f"Total conversations: {len(conv)} | Synthetic: {len(s_conv)} | Extra/test: {len(conv) - len(s_conv)}"
)
print(f"Total messages: {len(msg)} | In synthetic 100: {len(s_msg)}")
print("Role counts:\n", s_msg["role"].value_counts(dropna=False))
print("Anonymous vs known conversations:\n", s_conv["is_anonymous"].value_counts())
print(
    "Message count per conversation (min / median / max):",
    s_conv["message_count"].min(),
    s_conv["message_count"].median(),
    s_conv["message_count"].max(),
)

asst = s_msg[s_msg["role"] == "assistant"].copy()
non_welcome = asst[asst["route_id"] != "welcome"].copy()

print(
    "\nAssistant messages:",
    len(asst),
    "| Welcome:",
    (asst["route_id"] == "welcome").sum(),
    "| Non-welcome:",
    len(non_welcome),
)
print("Non-welcome ratings:\n", non_welcome["rating"].value_counts(dropna=False))

print("\n--- ROUTE METRICS (NON-WELCOME ASSISTANT RESPONSES) ---")
route_rows = []
for rid, grp in non_welcome.groupby("route_id"):
    tot = len(grp)
    pos = int((grp["rating"] == "positive").sum())
    neg = int((grp["rating"] == "negative").sum())
    unr = int(grp["rating"].isna().sum())
    rated = pos + neg
    neg_share_rated = round(neg / rated * 100, 1) if rated > 0 else np.nan
    route_rows.append(
        {
            "route_id": rid,
            "count": tot,
            "share_pct": round(tot / len(non_welcome) * 100, 1),
            "pos": pos,
            "neg": neg,
            "unrated": unr,
            "neg_pct_of_rated": neg_share_rated,
        }
    )

route_df = pd.DataFrame(route_rows).sort_values("count", ascending=False)
print(route_df.to_string(index=False))

print("\n--- FALLBACK USER QUERIES ---")
for _, r in non_welcome[non_welcome["route_id"] == "fallback"].iterrows():
    prev_user = s_msg[
        (s_msg["conversation_id"] == r["conversation_id"])
        & (s_msg["role"] == "user")
        & (s_msg["created_at_dt"] <= r["created_at_dt"])
    ].sort_values("created_at_dt")
    q = prev_user.iloc[-1]["content"] if len(prev_user) > 0 else "N/A"
    print(f"  rating={str(r['rating']):8s} | query='{q}'")

print("\n--- EMPTY RETRIEVED_DOCUMENTS CHECK (loan_info & card_blocking) ---")
rag_sub = non_welcome[non_welcome["route_id"].isin(["loan_info", "card_blocking"])]
empty_rag = rag_sub[
    rag_sub["retrieved_documents"].isna()
    | (rag_sub["retrieved_documents"].astype(str).str.strip().isin(["", "[]"]))
]
print(f"Empty retrieved_documents: {len(empty_rag)} / {len(rag_sub)}")

print("\n--- ACTION_RESULT ERRORS CHECK ---")
act_sub = non_welcome[non_welcome["action_result"].notna()].copy()
failed_actions = 0
for _, r in act_sub.iterrows():
    try:
        parsed = json.loads(str(r["action_result"]))
        if parsed.get("ok") is False:
            failed_actions += 1
            print(
                f"  Failed action | route={r['route_id']} | rating={r['rating']} | content={str(r['content'])[:90]}"
            )
    except Exception:
        pass
print("Total actions with ok=False:", failed_actions)

r_order = route_df["route_id"].tolist()
pos_c = [((non_welcome["route_id"] == r) & (non_welcome["rating"] == "positive")).sum() for r in r_order]
neg_c = [((non_welcome["route_id"] == r) & (non_welcome["rating"] == "negative")).sum() for r in r_order]
unr_c = [((non_welcome["route_id"] == r) & (non_welcome["rating"].isna())).sum() for r in r_order]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
y = np.arange(len(r_order))

ax1.barh(y, pos_c, color="#2e7d32", label="Positive")
ax1.barh(y, neg_c, left=pos_c, color="#c62828", label="Negative")
ax1.barh(y, unr_c, left=np.array(pos_c) + np.array(neg_c), color="#90a4ae", label="Unrated")
ax1.set_yticks(y)
ax1.set_yticklabels(r_order)
ax1.invert_yaxis()
ax1.set_xlabel("Assistant responses")
ax1.set_title("Routes and ratings (n = 110)")
ax1.legend(loc="lower right")
ax1.grid(axis="x", linestyle="--", alpha=0.4)

neg_rates = []
y_labels = []
for r in r_order:
    sub = non_welcome[non_welcome["route_id"] == r]
    rated_n = int(sub["rating"].notna().sum())
    neg_n = int((sub["rating"] == "negative").sum())
    pct = (neg_n / rated_n * 100) if rated_n > 0 else 0.0
    neg_rates.append(pct)
    y_labels.append(f"{r} ({neg_n}/{rated_n})")

bar_colors = ["#c62828" if v >= 50 else ("#ef6c00" if v >= 25 else "#2e7d32") for v in neg_rates]
ax2.barh(y, neg_rates, color=bar_colors)
ax2.set_yticks(y)
ax2.set_yticklabels(y_labels)
ax2.invert_yaxis()
ax2.set_xlim(0, 110)
ax2.set_xlabel("Negative share among rated (%)")
ax2.set_title("Negative rating rate by route")
ax2.grid(axis="x", linestyle="--", alpha=0.4)

plt.tight_layout()
plt.savefig(BASE_DIR / "routes_and_ratings.png", dpi=150)
plt.close()

known_nw = non_welcome[~non_welcome["is_anonymous"]]
anon_nw = non_welcome[non_welcome["is_anonymous"]]

fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
seg_labels = ["Known users\n(75 convs)", "Anonymous users\n(25 convs)"]
fb_pcts = [
    (known_nw["route_id"] == "fallback").mean() * 100,
    (anon_nw["route_id"] == "fallback").mean() * 100,
]
ho_pcts = [
    (known_nw["route_id"] == "agent_handoff").mean() * 100,
    (anon_nw["route_id"] == "agent_handoff").mean() * 100,
]

x = np.arange(len(seg_labels))
w = 0.35
axes[0].bar(x - w / 2, fb_pcts, width=w, label="Fallback (%)", color="#d84315")
axes[0].bar(x + w / 2, ho_pcts, width=w, label="Handoff (%)", color="#1565c0")
axes[0].set_xticks(x)
axes[0].set_xticklabels(seg_labels)
axes[0].set_ylabel("Share of non-welcome responses (%)")
axes[0].set_title("Fallback and Handoff by user type")
axes[0].legend()
axes[0].grid(axis="y", linestyle="--", alpha=0.4)

k_rated = known_nw[known_nw["rating"].notna()]
a_rated = anon_nw[anon_nw["rating"].notna()]
k_pos_pct = (k_rated["rating"] == "positive").mean() * 100
a_pos_pct = (a_rated["rating"] == "positive").mean() * 100

axes[1].bar(x - w / 2, [k_pos_pct, a_pos_pct], width=w, label="Positive (%)", color="#2e7d32")
axes[1].bar(x + w / 2, [100 - k_pos_pct, 100 - a_pos_pct], width=w, label="Negative (%)", color="#c62828")
axes[1].set_xticks(x)
axes[1].set_xticklabels(seg_labels)
axes[1].set_ylabel("Share among rated responses (%)")
axes[1].set_title("Positive vs. negative ratings")
axes[1].legend()
axes[1].grid(axis="y", linestyle="--", alpha=0.4)

plt.tight_layout()
plt.savefig(BASE_DIR / "user_segment_comparison.png", dpi=150)
plt.close()

print("Saved routes_and_ratings.png and user_segment_comparison.png")