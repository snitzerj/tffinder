from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Iterable, Sequence
from urllib.parse import urlencode

from ..scrapers.bbts import BigBadToyStoreScraper
from ..scrapers.showzstore import ShowZScraper
from ..scrapers.tfdirect import TFDirectScraper
from ..scrapers.tfsource import TFSourceScraper
from ..scrapers.tfsafari import TFSafariScraper
from ..scrapers.base import BaseScraper


@dataclass(frozen=True)
class HarvestRequest:
    url: str
    label: str
    search_term: str | None = None


class HarvestPlan(ABC):
    scraper_cls: type[BaseScraper]

    def __init__(self, max_pages: int = 20):
        self.max_pages = max_pages

    @abstractmethod
    def iter_requests(self) -> Iterable[HarvestRequest]:
        raise NotImplementedError


class SimpleSearchPlan(HarvestPlan):
    def __init__(self, scraper_cls: type[BaseScraper], base_url: str, query: str, max_pages: int = 20):
        super().__init__(max_pages)
        self.scraper_cls = scraper_cls
        self.base_url = base_url
        self.query = query

    def iter_requests(self) -> Iterable[HarvestRequest]:
        for page in range(1, self.max_pages + 1):
            yield HarvestRequest(
                url=f"{self.base_url}&page={page}",
                label=f"{self.query}-page-{page}",
                search_term=self.query,
            )


class BBTSPlan(SimpleSearchPlan):
    def __init__(self, max_pages: int = 40):
        super().__init__(
            BigBadToyStoreScraper,
            base_url="https://www.bigbadtoystore.com/Search?PageSize=50&SortOrder=BestSelling&SearchText=transformers",
            query="transformers",
            max_pages=max_pages,
        )


class TFSourcePlan(SimpleSearchPlan):
    def __init__(self, max_pages: int = 30):
        super().__init__(
            TFSourceScraper,
            base_url="https://www.tfsource.com/search/view/status/5/?search_fld=transformers",
            query="transformers",
            max_pages=max_pages,
        )


class ShowZPlan(SimpleSearchPlan):
    def __init__(self, max_pages: int = 30):
        super().__init__(
            ShowZScraper,
            base_url="https://www.showzstore.com/search/?Keyword=transformers",
            query="transformers",
            max_pages=max_pages,
        )


class TFDirectPlan(SimpleSearchPlan):
    def __init__(self, max_pages: int = 40):
        super().__init__(
            TFDirectScraper,
            base_url="https://www.tf-direct.com/search/?Keyword=transformers",
            query="transformers",
            max_pages=max_pages,
        )


class TFSafariPlan(HarvestPlan):
    scraper_cls = TFSafariScraper

    def __init__(self, terms: Sequence[str] | None = None):
        super().__init__(max_pages=1)
        self.terms = terms or ["optimus", "megatron", "prime", "combiner"]

    def iter_requests(self) -> Iterable[HarvestRequest]:
        for term in self.terms:
            params = {
                "q": term,
                "resources[type]": "product",
                "resources[limit]": "50",
                "resources[options][unavailable_products]": "last",
            }
            url = f"https://www.tfsafari.com/search/suggest.json?{urlencode(params)}"
            yield HarvestRequest(
                url=url,
                label=f"{term}",
                search_term=term,
            )
