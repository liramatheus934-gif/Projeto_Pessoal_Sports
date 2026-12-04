# ⚽ Sports Analytics: Previsão de Fadiga e Risco Logístico no Brasileirão (2020–2026)

Projeto de Ciência de Dados *end-to-end* desenvolvido para quantificar o impacto da densidade do calendário e das distâncias percorridas no desempenho dos clubes da Série A do Campeonato Brasileiro (**2020–2026**), apoiando decisões de rotação de elenco e prevenção de queda de rendimento.

---

## 🎯 Problema de Negócio
O calendário do futebol brasileiro impõe sequências intensas de partidas (intervalos de 72h) somadas a deslocamentos continentais ao longo das temporadas. O objetivo deste projeto é transformar registros brutos de partidas em **indicadores fisiológicos e logísticos** capazes de responder:
1. Qual o impacto real do pouco tempo de descanso e das longas viagens na taxa de derrotas dos clubes?
2. É possível antecipar o risco de derrota antes da partida usando apenas variáveis pré-jogo de carga, histórico recente e calendário?

---

## 🏗️ Arquitetura do Projeto (Pipeline Medalhão)

```text
[Dados Brutos 2020–2026 (Bronze)] 
       │  (Python: Pandas + Cálculo Geoespacial Haversine)
       ▼
[Dados Limpos & Desdobrados (Silver)] ──► [MySQL 8.0 Workbench]
                                                  │  (SQL Window Functions: RANGE BETWEEN, LAG)
                                                  ▼
                                        [Camada Gold (View Analítica)]
                                           ├──► Análise Exploratória (Seaborn / Matplotlib)
                                           ├──► Modelo Preditivo (Random Forest)
                                           └──► Simulador Interativo (Streamlit)

🛠️ Engenharia de Dados e Features (Camadas Silver & Gold)

Cada partida das temporadas 2020 a 2026 foi desdobrada na perspectiva de cada equipe (5300 observações clube/partida), permitindo calcular métricas individuais de desgaste através de SQL Window Functions (LAG, SUM/COUNT OVER RANGE BETWEEN):

    Fatores de Contexto e Mando: eh_mandante (Casa vs. Fora) e sequencia_fora_casa.

    Carga Fisiológica Aguda: dias_descanso, jogos_ultimos_7d e jogos_ultimos_14d.

    Desgaste Logístico: km_viagem_partida (distância geodésica via fórmula de Haversine entre estádios) e km_acumulado_14d.

    Momento Técnico e Alerta: media_pontos_5_jogos e alerta_fadiga_alta.

📊 Principais Achados (EDA)

    Fator Casa vs. Desgaste: Jogar como visitante após longos deslocamentos eleva significativamente a vulnerabilidade competitiva das equipes em comparação aos jogos como mandante.

    Janela Crítica de Recuperação: Clubes submetidos a intervalos curtos de descanso (≤ 3 dias) e alta quilometragem acumulada em 14 dias sofrem queda mensurável no aproveitamento de pontos ao longo das temporadas.

🤖 Modelagem Preditiva (Random Forest)

Para evitar vazamento de dados (data leakage), o modelo foi treinado com validação temporal estrita (primeiros 70% do histórico cronológico para treino e últimos 30% das temporadas mais recentes para teste), utilizando apenas variáveis disponíveis antes do apito inicial.

    Métricas no Conjunto de Teste:

        ROC-AUC: ROC-AUC Score: 0.640 (0.500 = aleatório)

        PR-AUC: PR-AUC Score:  0.475 (Baseline = 0.369)

    Fatores mais relevantes (Feature & Permutation Importance): O mando de campo (eh_mandante), o momento técnico recente (media_pontos_5_jogos) e a carga acumulada em 14 dias (km_acumulado_14d / jogos_ultimos_14d) concentraram o maior poder explicativo do risco de derrota.

🚀 Como Executar o Projeto

    Clonar o repositório e criar o ambiente virtual:
    Bash

    git clone [https://github.com/liramatheus934-gif/Projeto_Pessoal_Sports.git](https://github.com/liramatheus934-gif/Projeto_Pessoal_Sports.git)
    cd Projeto_Pessoal_Sports
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

    Executar o pipeline de modelagem:
    Bash

    python modelo_preditivo.py

    Iniciar o Simulador Interativo (Streamlit):
    Bash

    streamlit run dashboard.py

🔮 Limitações e Próximos Passos

    Granularidade Individual: Incorporar minutagem por atleta e histórico de lesões musculares para refinar o índice de fadiga além do nível coletivo do clube.

    Novas Variáveis Contextuais: Adicionar força relativa do adversário (rating Elo / posição na tabela) e altitude/clima das partidas.

    Experimentação de Modelos: Comparar o desempenho atual com algoritmos de Gradient Boosting (XGBoost / LightGBM) e calibração de probabilidades.