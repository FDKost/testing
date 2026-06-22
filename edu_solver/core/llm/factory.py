"""
core/llm/factory.py — LLM client & chain factory
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Type

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from env.settings import get_settings


@lru_cache(maxsize=1)
def get_llm(temperature: float = 0.0) -> BaseChatModel:
    """Return a cached ChatOpenAI instance."""
    cfg = get_settings()
    return ChatOpenAI(
        model=cfg.llm_model,
        api_key=cfg.openai_api_key,
        temperature=temperature,
    )


def structured_chain(
    prompt_template: ChatPromptTemplate,
    output_schema: Type[BaseModel],
    temperature: float = 0.0,
) -> Any:
    """Build: prompt | llm.with_structured_output(schema)."""
    llm = get_llm(temperature=temperature)
    return prompt_template | llm.with_structured_output(output_schema)


def json_chain(
    prompt_template: ChatPromptTemplate,
    temperature: float = 0.2,
) -> Any:
    """Build: prompt | llm | JsonOutputParser."""
    llm = get_llm(temperature=temperature)
    return prompt_template | llm | JsonOutputParser()
