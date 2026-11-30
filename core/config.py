"""Configuration management - all settings in one place"""
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import List
import json


@dataclass
class Config:
    """System configuration (config.json overrides these defaults)"""
    # Storage
    db_path: str = "lance_db"
    storage_path: str = "storage"
    conv_history_path: str = "conversations_fallback"
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"

    # LLM (Ollama)
    model_name: str = "qwen3.5:4b"
    temperature: float = 0.7
    num_ctx: int = 4096
    llm_timeout: int = 90             # seconds before giving up on Ollama
    think: bool = False
    max_reply_tokens: int = 512

    # Conversation memory (RAG over past Winter chats)
    rag_recent_limit: int = 6
    rag_semantic_limit: int = 4
    context_window: int = 4096  # kept so old configs still load

    # Persona: the agent speaks AS this person, in first person
    persona_name: str = "Maddi"
    agent_label: str = "agentWinter"
    owner_handles: List[str] = field(default_factory=lambda: ["agentmaddi", "madddyyyyi"])
    style_samples: int = 5            # real messages shown to the number-picker only
    style_words: str = "short, mostly lowercase, casual, chill, uses slang like lol, bro, tbh, ngl, fr"

    # Evidence + transport model
    transport_mode: str = "pick"      # algo | pick | write
    votes: int = 3                    # consensus picker votes (1 = off)
    evidence_k: int = 20              # candidates from each search
    vessels_k: int = 5                # vessels shown to the picker
    stability_min: float = 0.60       # stasis gate
    confidence_min: float = 0.45      # stasis gate
    winner_margin: float = 0.10       # clear-winner gap between #1 and #2
    agree_skip: bool = True           # yes/no: top 3 agree -> answer without the AI
    idk_mode: str = "ai"              # no evidence: "ai" = AI replies without inventing facts, "template" = plain idk
    opener_max_words: int = 10        # pick mode
    write_max_words: int = 25         # write mode
    # never quoted, never answered ("that's private"). Words or phrases, edit freely.
    private_topics: List[str] = field(default_factory=lambda: [
        "ozempic", "wegovy", "semaglutide", "medication", "meds", "diagnosis", "therapy", "therapist",
        "doctor", "thyroid", "cancer", "health", "weight", "pounds", "lbs", "address", "real name",
        "password", "phone number", "where do you work", "where u work", "social security"])
    synthesis: bool = True            # last resort: one checked sentence built from several quotes
    synth_max_words: int = 25
    threads: bool = True              # show messages right before/after a quote
    thread_window_sec: int = 180      # ...within this many seconds, same channel
    thread_max: int = 2               # ...at most this many on each side
    debug: bool = False               # print route / stasis / votes after each answer
    show_pipeline: bool = True        # one dim line under each answer: embeddings -> searches -> stasis -> route
    show_retrieval: bool = True       # under it: what vector, gradient and stasis each found by themselves
    stream_chat: bool = False         # true = stream word by word, but skips the "talks about me" check
    # cabinet system (4th result): localjev's fact drawers, see retrieval/cabinet_system.py
    cabinet_path: str = "~/localjev/twitch/facts"
    cabinet_min_stasis: float = 0.25  # learned facts below this stasis score are not shown
    cabinet_match_min: float = 0.45   # how well a question must match a drawer to show it
    # graph memory (5th result): see graph_memory/ and docs/GRAPH_MEMORY.md
    graph_path: str = "graph_db/winter.lbdb"
    graph_match_min: float = 0.6      # meaning match needed when the question's words aren't in the graph
    graph_stack: int = 6              # how many pieces of evidence the graph block stacks
    graph_later_sim: float = 0.50     # how similar two facts must be for a SAID_LATER label (change word)
    graph_merge_sim: float = 0.92     # near-duplicate facts above this become one fact
    graph_core_min: float = 0.7       # salience needed to be a ★ core fact
    graph_session_gap_min: int = 30   # chat quiet this long (minutes) = a new session
    graph_context_sec: int = 300      # viewers' messages kept when within this many seconds of yours
    graph_reply_sec: int = 180        # your message within this many seconds of a viewer's = a reply

    @classmethod
    def load(cls, config_path: str = "config.json"):
        path = Path(config_path)
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text())
        except Exception as e:
            print(f"⚠️  config.json unreadable ({e}), using defaults")
            return cls()
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            print(f"⚠️  Ignoring unknown config keys: {', '.join(sorted(unknown))}")
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self, config_path: str = "config.json"):
        with open(config_path, 'w') as f:
            json.dump(self.__dict__, f, indent=2)
