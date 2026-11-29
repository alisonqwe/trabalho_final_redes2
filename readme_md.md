# Análise Experimental de Controle de Congestionamento (TCP CUBIC vs. BBR) e Retomada de Sessão (0-RTT) em Redes Degradadas

Trabalho Final (N3) da disciplina de **Redes de Computadores II** — Bacharelado em Sistemas de Informação, Universidade Federal do Piauí (UFPI - Campus Senador Helvídio Nunes de Barros, Picos - PI).

* **Autor:** Alison do Vale Santos
* **Vídeo de Apresentação e Demonstração:** https://youtu.be/0hrBV9cGY3E
* **Repositório:** https://github.com/alisonqwe/trabalho_final_redes2

---

## 1. Objetivo

Avaliar empiricamente dois mecanismos modernos da camada de transporte em ambiente controlado com contêineres Docker e emulação de rede via Linux Traffic Control (`tc netem`), confrontando os dados experimentais com a fundamentação teórica de Tanenbaum et al. (6ª ed.):

1. **Bloco A (Controle de Congestionamento):** Desempenho de vazão (Mbps) e retransmissões entre o algoritmo orientado a perda **TCP CUBIC** e o orientado a modelo **TCP BBR** em cenários LAN e WAN com perda estocástica de 2%.
2. **Bloco B (Latência Inicial — TTFB):** Tempo até o primeiro byte entre **HTTPS (HTTP/2 sobre TCP+TLS)**, **HTTP/3 Cold (QUIC 1-RTT)** e **HTTP/3 Warm com Session Resumption (0-RTT)**.

---

## 2. Topologia e Estrutura do Projeto

Os experimentos operam sobre uma rede privada em ponte Docker (`net_bench` — `172.25.0.0/16`) composta por quatro contêineres isolados:

* `server_tcp_cc` (`172.25.0.10`): Servidor `iperf3` em Alpine Linux.
* `client_iperf` (`172.25.0.51`): Cliente `iperf3` com `iproute2` (`tc netem` aplicado na saída `eth0`).
* `server_http3_quic` (`172.25.0.30`): Servidor web **Caddy v2.7** com suporte nativo a HTTP/2 e HTTP/3 (QUIC/UDP 443) e `tc netem` na saída `eth0`, servindo o objeto estático `1kb.bin`.
* `client_bench` (`172.25.0.50`): Cliente web com `curl` compilado com `nghttp3`/`quiche` (`--http2` e `--http3-only`).

### Arquivos do Repositório

```text
trabalho_final_redes2/
├── docker-compose.yml       # Orquestração dos 4 contêineres e rede 172.25.0.0/16
├── Dockerfile.iperf         # Imagem Alpine com iperf3 e iproute2
├── Dockerfile.curl-http3    # Imagem cliente com curl + suporte nativo a HTTP/3
├── Caddyfile                # Configuração TLS e protocolos h1/h2/h3 do servidor Caddy
├── run_n3.py                # Orquestrador automatizado dos 6 cenários (n = 5 repetições)
├── gerar_graficos.py        # Script Matplotlib para geração dos gráficos estatísticos
├── results/                 # Dados consolidados (JSON/CSV) e figuras PNG geradas
└── README.md                # Documentação de reprodução
```

---

## 3. Como Reproduzir os Experimentos

### Pré-requisitos (Host Linux)
* Docker e Docker Compose v2
* Python 3.10+ com `matplotlib` e `numpy`
* Módulos de kernel `tcp_bbr` e `sch_netem` disponíveis

### Passo a Passo

1. **Carregue os módulos de kernel e suba os contêineres:**
   ```bash
   sudo modprobe tcp_bbr sch_netem
   docker compose up -d --build
   ```

2. **Execute a bateria completa de testes ($n = 5$ amostras por cenário):**
   ```bash
   python3 run_n3.py
   ```
   *(Os resultados brutos e agregados serão salvos em `results/dados_brutos_n3.json` e `results/resumo_n3.csv`.)*

3. **Gere os gráficos comparativos com barras de erro:**
   ```bash
   python3 gerar_graficos.py
   ```

4. **Encerre o ambiente ao finalizar:**
   ```bash
   docker compose down
   ```

---

## 4. Resumo dos Resultados Obtidos ($n = 5$)

### Bloco A — Controle de Congestionamento (Fluxos TCP de 15 s)

| ID | Algoritmo | Cenário (`tc netem`) | Vazão Média ± DP (Mbps) | Retransmissões |
| :--- | :--- | :--- | :---: | :---: |
| `E01` | TCP CUBIC | LAN (1 ms RTT, 0% perda) | $21411,90 \pm 535,28$ | 225 |
| `E02` | TCP CUBIC | WAN (50 ms RTT, 2% perda) | $6,49 \pm 3,89$ | 1023 |
| `E03` | TCP BBR | WAN (50 ms RTT, 2% perda) | $7,22 \pm 2,64$ | 970 |

### Bloco B — Latência de Handshake e Session Resumption (TTFB para 1 KB)

| ID | Protocolo / Modo | Cenário (`tc netem`) | TTFB Médio ± DP (ms) | Redução vs. HTTP/2 |
| :--- | :--- | :--- | :---: | :---: |
| `E04` | HTTPS (HTTP/2 sobre TCP+TLS) | WAN (50 ms RTT, 0% perda) | $79,09 \pm 0,56$ | — |
| `E05` | HTTP/3 Cold (QUIC 1-RTT) | WAN (50 ms RTT, 0% perda) | $54,60 \pm 0,63$ | $-30,96\%$ |
| `E06` | HTTP/3 Warm (Resumed / 0-RTT) | WAN (50 ms RTT, 0% perda) | $25,93 \pm 0,22$ | $-67,21\%$ |