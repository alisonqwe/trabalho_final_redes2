import subprocess
import json
import csv
import time
import statistics

CLIENT_IPERF = "client_iperf"
IP_TCP = "172.25.0.10"
REPETICOES = 5
DURACAO_IPERF = 15

def run_cmd(cmd, ignore_error=False):
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if res.returncode != 0 and not ignore_error:
        raise RuntimeError(f"Erro ao executar '{cmd}':\n{res.stderr}")
    return res.stdout.strip()

def limpar_tc():
    run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc del dev eth0 root", ignore_error=True)

def configurar_tc(regra):
    limpar_tc()
    run_cmd(f"docker exec --privileged {CLIENT_IPERF} tc qdisc add dev eth0 root netem {regra}")

def set_tcp_cc(algo):
    run_cmd(f"sudo sysctl -w net.ipv4.tcp_congestion_control={algo}")

def executar_iperf(cenario_id, algo, regra_tc):
    print(f"\n[{cenario_id}] Iniciando TCP {algo.upper()} | netem (egress cliente): {regra_tc}")
    set_tcp_cc(algo)
    configurar_tc(regra_tc)
    amostras = []

    for i in range(1, REPETICOES + 1):
        print(f"  -> Amostra {i}/{REPETICOES} ({DURACAO_IPERF}s)...", end=" ", flush=True)
        saida = run_cmd(f"docker exec {CLIENT_IPERF} iperf3 -c {IP_TCP} -t {DURACAO_IPERF} -J")
        dados = json.loads(saida)
        mbps = dados["end"]["sum_received"]["bits_per_second"] / 1e6
        retrans = dados["end"]["sum_sent"]["retransmits"]
        print(f"{mbps:.2f} Mbps | Retrans: {retrans}")
        amostras.append({
            "repeticao": i,
            "vazao_mbps": round(mbps, 4),
            "retransmissoes": retrans
        })
        time.sleep(1)

    return amostras

def main():
    with open("results/dados_brutos_n3.json", "r", encoding="utf-8") as f:
        resultados_brutos = json.load(f)

    try:
        resultados_brutos["bloco_a"]["E01_CUBIC_LAN"] = executar_iperf("E01", "cubic", "delay 0.5ms")
        resultados_brutos["bloco_a"]["E02_CUBIC_WAN"] = executar_iperf("E02", "cubic", "delay 25ms loss 2%")
        resultados_brutos["bloco_a"]["E03_BBR_WAN"] = executar_iperf("E03", "bbr", "delay 25ms loss 2%")
    finally:
        print("\nLimpando regras tc netem e restaurando TCP CUBIC...")
        limpar_tc()
        set_tcp_cc("cubic")

    with open("results/dados_brutos_n3.json", "w", encoding="utf-8") as f:
        json.dump(resultados_brutos, f, indent=2, ensure_ascii=False)

    with open("results/resumo_n3.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "Cenario", "Metrica", "Media", "Desvio_Padrao", "Total_Retransmissoes"])

        for k, lista in resultados_brutos["bloco_a"].items():
            vals = [x["vazao_mbps"] for x in lista]
            retrs = sum(x["retransmissoes"] for x in lista)
            writer.writerow([k.split("_")[0], k, "Vazao (Mbps)", round(statistics.mean(vals), 2), round(statistics.stdev(vals), 2), retrs])

        for k, lista in resultados_brutos["bloco_b"].items():
            vals = [x["ttfb_ms"] for x in lista]
            writer.writerow([k.split("_")[0], k, "TTFB (ms)", round(statistics.mean(vals), 2), round(statistics.stdev(vals), 2), "-"])

    print("\nBloco A atualizado com sucesso!")

if __name__ == "__main__":
    main()
