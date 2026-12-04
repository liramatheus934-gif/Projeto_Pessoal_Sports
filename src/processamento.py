import numpy as np
import pandas as pd
from sqlalchemy import create_engine

DB_URL = "mysql+pymysql://root:minha_senha@localhost:3306/Analise_Fadiga_Sports"

# 1. Coordenadas das sedes dos 30 clubes (2020 a 2026) - nomes já padronizados
SEDES_CLUBES = {
    'América-MG': (-19.9083, -43.9178),
    'Athletico-PR': (-25.4483, -49.2769),
    'Atlético-GO': (-16.6644, -49.2869),
    'Atlético-MG': (-19.9300, -44.0139),
    'Avaí': (-27.6664, -48.5317),
    'Bahia': (-12.9786, -38.5042),
    'Botafogo': (-22.8931, -43.2922),
    'Ceará': (-3.8072, -38.5225),
    'Chapecoense': (-27.1039, -52.6069),
    'Corinthians': (-23.5453, -46.4742),
    'Coritiba': (-25.4211, -49.2594),
    'Criciúma': (-28.6844, -49.3675),
    'Cruzeiro': (-19.8658, -43.9711),
    'Cuiabá': (-15.6039, -56.1206),
    'Flamengo': (-22.9122, -43.2303),
    'Fluminense': (-22.9122, -43.2303),
    'Fortaleza': (-3.8072, -38.5225),
    'Goiás': (-16.7183, -49.2619),
    'Grêmio': (-29.9739, -51.1950),
    'Internacional': (-30.0656, -51.2358),
    'Juventude': (-29.1628, -51.1764),
    'Mirassol': (-20.8186, -49.5078),
    'Palmeiras': (-23.5275, -46.6783),
    'Red Bull Bragantino': (-22.9617, -46.5364),
    'Remo': (-1.4486, -48.4669),
    'Santos': (-23.9511, -46.3389),
    'Sport': (-8.0628, -34.9031),
    'São Paulo': (-23.6000, -46.7200),
    'Vasco': (-22.8908, -43.2281),
    'Vitória': (-12.9189, -38.4272)
}


def calcular_haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calcula a distância em km entre dois pontos geográficos."""
    raio_terra = 6371.0
    lat1_r, lon1_r, lat2_r, lon2_r = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1_r) * np.cos(lat2_r) * np.sin(dlon / 2) ** 2
    return round(raio_terra * 2 * np.arcsin(np.sqrt(a)), 2)


def executar_pipeline(caminho_csv_saida: str) -> pd.DataFrame:
    engine = create_engine(DB_URL)

    # 1. Ler a tabela partidas_silver (2020 a 2026) direto do MySQL
    df = pd.read_sql("SELECT * FROM partidas_silver", con=engine)
    df['data'] = pd.to_datetime(df['data'])
    df['estadio'] = df['arena'].astype(str).str.strip()

    # Criar ID único para cada partida ordenado por temporada e data
    df = df.sort_values(['temporada', 'data']).reset_index(drop=True)
    df['id_partida'] = df.index + 1

    # 2. Desdobrar a tabela: 1 linha para o Mandante + 1 linha para o Visitante
    mandantes = pd.DataFrame({
        'temporada': df['temporada'],
        'id_partida': df['id_partida'],
        'data': df['data'],
        'clube': df['mandante'],
        'adversario': df['visitante'],
        'mando': 'Casa',
        'estadio': df['estadio'],
        'gols_pro': df['mandante_placar'],
        'gols_contra': df['visitante_placar'],
        'lat_estadio': df['lat_jogo'],
        'lon_estadio': df['lon_jogo'],
    })

    visitantes = pd.DataFrame({
        'temporada': df['temporada'],
        'id_partida': df['id_partida'],
        'data': df['data'],
        'clube': df['visitante'],
        'adversario': df['mandante'],
        'mando': 'Fora',
        'estadio': df['estadio'],
        'gols_pro': df['visitante_placar'],
        'gols_contra': df['mandante_placar'],
        'lat_estadio': df['lat_jogo'],
        'lon_estadio': df['lon_jogo'],
    })

    df_clubes = pd.concat([mandantes, visitantes], ignore_index=True)
    df_clubes = df_clubes.sort_values(['temporada', 'clube', 'data']).reset_index(drop=True)

    # 3. Calcular pontos conquistados e saldo de gols
    df_clubes['saldo_gols'] = df_clubes['gols_pro'] - df_clubes['gols_contra']
    df_clubes['pontos'] = np.select(
        [df_clubes['saldo_gols'] > 0, df_clubes['saldo_gols'] == 0],
        [3, 1],
        default=0
    )

    # 4. Adicionar coordenadas da sede de cada clube
    df_clubes['lat_sede'] = df_clubes['clube'].map(lambda c: SEDES_CLUBES[c][0])
    df_clubes['lon_sede'] = df_clubes['clube'].map(lambda c: SEDES_CLUBES[c][1])

    # 5. Calcular dias de descanso e km viajados DENTRO DA MESMA TEMPORADA
    df_clubes['data_anterior'] = df_clubes.groupby(['clube', 'temporada'])['data'].shift(1)
    df_clubes['lat_estadio_ant'] = df_clubes.groupby(['clube', 'temporada'])['lat_estadio'].shift(1)
    df_clubes['lon_estadio_ant'] = df_clubes.groupby(['clube', 'temporada'])['lon_estadio'].shift(1)
    df_clubes['dias_descanso'] = (df_clubes['data'] - df_clubes['data_anterior']).dt.days

    distancias = []
    for row in df_clubes.itertuples():
        if pd.isna(row.lat_estadio):
            dist = np.nan
        elif pd.isna(row.dias_descanso):
            # 1º jogo da temporada: distância da sede até o estádio do jogo
            dist = calcular_haversine(row.lat_sede, row.lon_sede, row.lat_estadio, row.lon_estadio)
        elif row.dias_descanso <= 3:
            # Viagem direta entre estádios (sem retorno à base)
            dist = calcular_haversine(row.lat_estadio_ant, row.lon_estadio_ant, row.lat_estadio, row.lon_estadio)
        else:
            # Retorno à sede + viagem ao próximo jogo
            volta = calcular_haversine(row.lat_estadio_ant, row.lon_estadio_ant, row.lat_sede, row.lon_sede)
            ida = calcular_haversine(row.lat_sede, row.lon_sede, row.lat_estadio, row.lon_estadio)
            dist = volta + ida
        distancias.append(dist)

    df_clubes['km_viagem_partida'] = distancias

    # Formatar data como string YYYY-MM-DD para compatibilidade com STR_TO_DATE na view do MySQL
    df_clubes['data'] = df_clubes['data'].dt.strftime('%Y-%m-%d')

    # Salvar CSV local e atualizar a tabela partidas_clubes_silver no MySQL
    df_clubes.to_csv(caminho_csv_saida, index=False)
    df_clubes.to_sql(name='partidas_clubes_silver', con=engine, if_exists='replace', index=False)

    print(f"Pipeline concluído! {len(df_clubes)} registros salvos no CSV e na tabela partidas_clubes_silver do MySQL.")
    return df_clubes


if __name__ == "__main__":
    executar_pipeline(
        caminho_csv_saida="data/processed/partidas_clubes_silver.csv"
    )