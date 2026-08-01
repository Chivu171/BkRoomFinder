from dataclasses import dataclass
from typing import Optional
from pydantic import BaseModel
import yaml
from pathlib import Path


@dataclass
class SelectorConfig:
    title: str = "h1, .title"
    price: str = ".price, .cost"
    area: str = ".area, .size"
    address: str = ".address, .location"
    description: str = ".description, .content, .detail"
    images: str = "img"
    phones: str = ".phone, .contact"
    amenities: str = ".amenities li, .features li"
    host_name: str = ".author, .seller, .host"


@dataclass
class SiteConfig:
    key: str
    name: str
    base_url: str
    search_url: str
    list_selector: str
    pagination: str
    max_pages: int
    detail_selectors: SelectorConfig
    rate_limit_ms: int = 2000
    requires_js: bool = True
    anti_bot: str = "none"
    groups: Optional[list[str]] = None
    use_api_fallback: bool = False


def load_sites_config(config_path: Optional[str] = None) -> dict[str, SiteConfig]:
    """Load site configurations from YAML."""
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config" / "sites.yaml"
    
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    
    # Handle nested 'sites' key
    if "sites" in data:
        data = data["sites"]
    
    sites = {}
    for key, cfg in data.items():
        if key == "default":
            continue
        
        selectors = SelectorConfig(**cfg.get("detail_selectors", {}))
        
        sites[key] = SiteConfig(
            key=key,
            name=cfg.get("name", key),
            base_url=cfg.get("base_url", ""),
            search_url=cfg.get("search_url", ""),
            list_selector=cfg.get("list_selector", ""),
            pagination=cfg.get("pagination", ""),
            max_pages=cfg.get("max_pages", 50),
            detail_selectors=selectors,
            rate_limit_ms=cfg.get("rate_limit_ms", 2000),
            requires_js=cfg.get("requires_js", True),
            anti_bot=cfg.get("anti_bot", "none"),
            groups=cfg.get("groups"),
            use_api_fallback=cfg.get("use_api_fallback", False),
        )
    
    return sites


# Default config for fallback
DEFAULT_SELECTORS = SelectorConfig()