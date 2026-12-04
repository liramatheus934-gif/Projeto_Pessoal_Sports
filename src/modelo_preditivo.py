from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    roc_auc_score,
)


def treinar_e_avaliar_modelo(caminho_gold: str, caminho_grafico: str = "notebooks/grafico_importancia_variaveis.png"):
    # 1. Carregar a tabela final (Camada Gold)
    df = pd.read_csv(caminho_gold)
    df["data_jogo"] = pd.to_datetime(df["data_jogo"])

    # Ordenar cronologicamente (e por time para desempate determinístico)
    colunas_ordenacao = ["data_jogo", "time"] if "time" in df.columns else ["data_jogo"]
    df = df.sort_values(colunas_ordenacao).reset_index(drop=True)

    # Remover rodadas iniciais sem histórico consolidado
    df_modelo = df.dropna(subset=["media_pontos_5_jogos", "dias_descanso"]).copy()

    # Padronizar variáveis binárias para inteiro (0 ou 1)
    df_modelo["eh_mandante"] = (df_modelo["mando"].str.strip().str.lower() == "casa").astype(int)
    df_modelo["alerta_fadiga_alta"] = df_modelo["alerta_fadiga_alta"].astype(int)

    # 2. Definir as variáveis explicativas (Features) e o alvo (Target)
    features = [
        "eh_mandante",
        "dias_descanso",
        "km_viagem_partida",
        "jogos_ultimos_7d",
        "jogos_ultimos_14d",
        "km_acumulado_14d",
        "media_pontos_5_jogos",
        "sequencia_fora_casa",
        "alerta_fadiga_alta",
    ]
    target = "flag_derrota"

    # Garantir ausência de nulos nas features e no target
    df_modelo = df_modelo.dropna(subset=features + [target]).copy()
    df_modelo[target] = df_modelo[target].astype(int)

    # 3. Divisão Temporal estrita por DATA (~70% Treino / ~30% Teste)
    # Evita que jogos da mesma data/rodada fiquem divididos entre treino e teste
    data_corte = df_modelo["data_jogo"].quantile(0.70)
    treino = df_modelo[df_modelo["data_jogo"] <= data_corte]
    teste = df_modelo[df_modelo["data_jogo"] > data_corte]

    X_train, y_train = treino[features], treino[target]
    X_test, y_test = teste[features], teste[target]

    print(f"Data de corte: {data_corte.date()}")
    print(f"Jogos no Treino: {len(X_train)} | Jogos no Teste: {len(X_test)}")
    print(f"Taxa real de derrotas no Teste (Baseline): {y_test.mean():.1%}\n")

    # 4. Treinar o modelo Random Forest
    modelo = RandomForestClassifier(
        n_estimators=300,
        max_depth=5,
        min_samples_leaf=10,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    modelo.fit(X_train, y_train)

    # 5. Avaliar no conjunto de Teste
    previsoes = modelo.predict(X_test)
    probabilidades = modelo.predict_proba(X_test)[:, 1]

    print("--- Relatório de Classificação (Previsão de Derrota) ---")
    print(classification_report(y_test, previsoes, target_names=["Não Derrota (0)", "Derrota (1)"]))

    cm = confusion_matrix(y_test, previsoes)
    print("Matriz de Confusão (Linhas = Real, Colunas = Previsto):")
    print(cm)

    roc_auc = roc_auc_score(y_test, probabilidades)
    pr_auc = average_precision_score(y_test, probabilidades)
    print(f"\nROC-AUC Score: {roc_auc:.3f} (0.500 = aleatório)")
    print(f"PR-AUC Score:  {pr_auc:.3f} (Baseline = {y_test.mean():.3f})")

    # 6. Calcular Importância por Permutação no Teste (mais confiável que Gini para variáveis mistas)
    perm_imp = permutation_importance(
        modelo, X_test, y_test, n_repeats=30, random_state=42, scoring="roc_auc", n_jobs=-1
    )

    importancias = pd.DataFrame({
        "variavel": features,
        "importancia_gini": modelo.feature_importances_,
        "importancia_permutacao": perm_imp.importances_mean,
    }).sort_values("importancia_gini", ascending=False)

    print("\n--- Ranking de Importância das Variáveis ---")
    print(importancias.to_string(index=False))

    # 7. Salvar gráfico com criação segura de diretório
    output_path = Path(caminho_grafico)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    plt.figure(figsize=(9, 5))
    sns.barplot(data=importancias, x="importancia_gini", y="variavel", color="#2b5c8f")
    plt.title("Quais Fatores Mais Pesam no Risco de Derrota? (Random Forest)", fontsize=12, fontweight="bold")
    plt.xlabel("Importância Relativa no Modelo (Gini)")
    plt.ylabel("")
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    print(f"\nGráfico salvo em: {output_path}")


if __name__ == "__main__":
    treinar_e_avaliar_modelo("data/processed/partidas_fadiga_gold.csv")