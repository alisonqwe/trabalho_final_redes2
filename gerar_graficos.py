import json
import statistics
import matplotlib.pyplot as plt
import numpy as np

with open("results/dados_brutos_n3.json", "r", encoding="utf-8") as f:
    dados = json.load(f)

plt.rcParams.update({"font.size": 10, "figure.dpi": 300})

# ==========================================
# GRÁFICO 1: Bloco A - Vazão Média (Mbps)
# ==========================================
cenarios_a = ["E01_CUBIC_LAN", "E02_CUBIC_WAN", "E03_BBR_WAN"]
labels_a = ["E01: TCP CUBIC\n(LAN: 1ms, 0% perda)", "E02: TCP CUBIC\n(WAN: 50ms, 2% perda)", "E03: TCP BBR\n(WAN: 50ms, 2% perda)"]
medias_a = [statistics.mean([x["vazao_mbps"] for x in dados["bloco_a"][c]]) for c in cenarios_a]
desvios_a = [statistics.stdev([x["vazao_mbps"] for x in dados["bloco_a"][c]]) for c in cenarios_a]
cores_a = ["#2b5c8f", "#c0392b", "#27ae60"]

fig, ax = plt.subplots(figsize=(7.5, 4.5))
x_pos_a = np.arange(len(labels_a))
bars_a = ax.bar(x_pos_a, medias_a, yerr=desvios_a, capsize=6, color=cores_a, edgecolor="black", width=0.52, error_kw={"elinewidth": 1.5, "ecolor": "black"})

ax.set_yscale("log")
ax.set_ylim(1, 100000)
ax.set_ylabel("Vazão Média (Mbps) - Escala Logarítmica", fontweight="bold")
ax.set_title("Bloco A: Impacto do Controle de Congestionamento na Vazão (n = 5)", fontweight="bold", pad=12)
ax.set_xticks(x_pos_a)
ax.set_xticklabels(labels_a)
ax.grid(axis="y", linestyle="--", alpha=0.5, which="both")

for bar, media, desvio in zip(bars_a, medias_a, desvios_a):
    y_val = media + desvio
    ax.text(bar.get_x() + bar.get_width() / 2, y_val * 1.25, f"{media:.2f} ± {desvio:.2f}\nMbps", ha="center", va="bottom", fontsize=9, fontweight="bold")

plt.tight_layout()
plt.savefig("results/grafico1_vazao_cc.png")
plt.close()

# ==========================================
# GRÁFICO 2: Bloco B - TTFB Médio (ms)
# ==========================================
cenarios_b = ["E04_HTTP2", "E05_HTTP3_Cold", "E06_HTTP3_Warm"]
labels_b = ["E04: HTTPS (HTTP/2)\nTCP + TLS (3 RTTs)", "E05: HTTP/3 Cold\nQUIC 1-RTT (2 RTTs)", "E06: HTTP/3 Warm\nResumption / 0-RTT (1 RTT)"]
medias_b = [statistics.mean([x["ttfb_ms"] for x in dados["bloco_b"][c]]) for c in cenarios_b]
desvios_b = [statistics.stdev([x["ttfb_ms"] for x in dados["bloco_b"][c]]) for c in cenarios_b]
cores_b = ["#7f8c8d", "#2980b9", "#16a085"]

fig, ax = plt.subplots(figsize=(7.5, 4.5))
x_pos_b = np.arange(len(labels_b))
bars_b = ax.bar(x_pos_b, medias_b, yerr=desvios_b, capsize=6, color=cores_b, edgecolor="black", width=0.52, error_kw={"elinewidth": 1.5, "ecolor": "black"})

ax.set_ylim(0, 98)
ax.set_ylabel("Tempo até o Primeiro Byte - TTFB (ms)", fontweight="bold")
ax.set_title("Bloco B: Latência de Handshake e Session Resumption em WAN (n = 5)", fontweight="bold", pad=12)
ax.set_xticks(x_pos_b)
ax.set_xticklabels(labels_b)
ax.grid(axis="y", linestyle="--", alpha=0.5)

for bar, media, desvio in zip(bars_b, medias_b, desvios_b):
    y_val = media + desvio
    ax.text(bar.get_x() + bar.get_width() / 2, y_val + 2.5, f"{media:.2f} ± {desvio:.2f} ms", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

plt.tight_layout()
plt.savefig("results/grafico2_ttfb_quic.png")
plt.close()

print("Graficos gerados com sucesso em results/grafico1_vazao_cc.png e results/grafico2_ttfb_quic.png!")