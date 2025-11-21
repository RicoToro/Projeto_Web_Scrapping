# BIBLIOTECA "REVIEWS" MODIFICADA DA API GOOGLE_PLAY_SCRAPER
#GOOGLE PLAY

import json
from time import sleep
from typing import List, Optional, Tuple
from google_play_scraper import Sort
from google_play_scraper.constants.element import ElementSpecs
from google_play_scraper.constants.regex import Regex
from google_play_scraper.constants.request import Formats
from google_play_scraper.utils.request import post

MAX_COUNT_EACH_FETCH = 199

class _ContinuationToken:
    __slots__ = (
        "token",
        "lang",
        "country",
        "sort",
        "count",
        "filter_score_with",
        "filter_device_with",
    )

    def __init__(self, token, lang, country, sort, count, filter_score_with, filter_device_with):
        self.token = token
        self.lang = lang
        self.country = country
        self.sort = sort
        self.count = count
        self.filter_score_with = filter_score_with
        self.filter_device_with = filter_device_with

def _fetch_review_items(url: str, app_id: str, sort: int, count: int, filter_score_with: Optional[int], filter_device_with: Optional[int], pagination_token: Optional[str]):
    dom = post(
        url,
        Formats.Reviews.build_body(
            app_id,
            sort,
            count,
            "null" if filter_score_with is None else filter_score_with,
            "null" if filter_device_with is None else filter_device_with,
            pagination_token,
        ),
        {"content-type": "application/x-www-form-urlencoded"},
    )
    match = json.loads(Regex.REVIEWS.findall(dom)[0])
    return json.loads(match[0][2])[0], json.loads(match[0][2])[-2][-1]



def reviews(app_id: str, lang: str = "en", country: str = "us", sort: Sort = Sort.NEWEST, count: int = 100, filter_score_with: int = None, filter_device_with: int = None, continuation_token: _ContinuationToken = None) -> Tuple[List[dict], _ContinuationToken]:
    sort = sort.value

    if continuation_token is not None:
        token = continuation_token.token
        if token is None:
            return ([], continuation_token)
        lang = continuation_token.lang
        country = continuation_token.country
        sort = continuation_token.sort
        count = continuation_token.count
        filter_score_with = continuation_token.filter_score_with
        filter_device_with = continuation_token.filter_device_with
    else:
        token = None

    url = Formats.Reviews.build(lang=lang, country=country)
    _fetch_count = count
    result = []

    while True:
        if _fetch_count == 0:
            break
        if _fetch_count > MAX_COUNT_EACH_FETCH:
            _fetch_count = MAX_COUNT_EACH_FETCH

        try:
            review_items, token = _fetch_review_items(url, app_id, sort, _fetch_count, filter_score_with, filter_device_with, token)
        except (TypeError, IndexError):
            token = continuation_token.token
            continue

        for review in review_items:
            result.append({k: spec.extract_content(review) for k, spec in ElementSpecs.Review.items()})

        _fetch_count = count - len(result)
        if isinstance(token, list):
            token = None
            break

    return (result, _ContinuationToken(token, lang, country, sort, count, filter_score_with, filter_device_with))

# INICIO DO CÓDIGO PARA SCRAPE

from google_play_scraper import Sort
import pandas as pd
from datetime import datetime
from tqdm import tqdm
import time

app_id = 'com.neowizgames.game.browndust2'  # Colocar ID do APP desejado

# Defina as datas de início e fim para o filtro
start_date = datetime(2025, 6, 1)  # Data de início
end_date = datetime(2025, 6, 30)   # Data de fim

result = []
continuation_token = None
reviews_count = 6 # Quantidade de Reviews desejada
max_attempts = 5  # Número máximo de tentativas sem novos resultados
collected_ids = set()  # Para evitar duplicatas

with tqdm(total=reviews_count, position=0, leave=True) as pbar:
    attempts = 0
    while attempts < max_attempts:
        new_result, continuation_token = reviews(
            app_id,
            continuation_token=continuation_token,
            lang='pt',  # Linguagem
            country='br',  # País
            sort=Sort.NEWEST,  # Pega as reviews mais recentes
            filter_score_with=None,
            count=100  # Reduzido para 100
        )

        print(f"Token de continuação: {continuation_token.token if continuation_token else None}")

        if not new_result:
            print("Nenhum novo resultado encontrado.")
            attempts += 1
            time.sleep(2)  # Espera antes da próxima tentativa
            continue

        new_reviews_count = 0  # Contador de novas reviews

        # Filtrar reviews pela data
        for review in new_result:
            review_date = datetime.fromtimestamp(review['at'] / 1000) if isinstance(review['at'], int) else review['at']
            
            if start_date <= review_date <= end_date:
                if review['reviewId'] not in collected_ids:  # Evitar duplicatas
                    collected_ids.add(review['reviewId'])
                    result.append(review)
                    new_reviews_count += 1

        pbar.update(new_reviews_count)
        print(f"Total de novas reviews coletadas nesta iteração: {new_reviews_count}")
        print(f"Total de reviews coletadas até agora: {len(result)}")

        # Verifica se o número total de reviews coletadas atingiu o desejado
        if len(result) >= reviews_count:
            print("Quantidade desejada de reviews coletadas. Encerrando.")
            break

        if continuation_token is None or continuation_token.token is None:
            print("Nenhum token de continuação disponível. Encerrando.")
            break

        attempts = 0  # Reseta o contador de tentativas
        time.sleep(2)  # Adiciona uma pausa entre as requisições

# Criar o DataFrame e exportar
if result:  # Verifica se há resultados antes de criar o DataFrame
    df = pd.DataFrame(result)
    print(f"Número total de reviews coletadas: {len(df)}")

    df = df.drop(['userImage', 'thumbsUpCount', 'repliedAt', 'reviewCreatedVersion', 'userName', 'replyContent'], axis=1)
    df = df.rename(columns={"reviewId": "answer_id", "content": "answer_text", "score": "answer_score", "at": "answer_time", "appVersion": "AppVersion"}, errors="raise")
    df = df.reindex(columns=['answer_id', 'answer_text', 'answer_score', 'answer_time', 'AppVersion'])
    df.insert(loc=4, column='source', value='Google Play')
    df.insert(loc=5, column='company_id', value='xp trader')
    df.to_csv('./A13.csv', encoding='utf-8-sig', index=False)  # Modificar o path como desejar
else:

    print("Nenhuma review coletada para salvar.")
