"""The chat window. Answer first, the evidence folded into one line, and /details opens it."""
import re

import pink
from core import colors
from toolbox import box
from tui import keys, look, save, who
from tui.live import Live
from ui.terminal import keys_paused

COMMANDS = [("details", "everything behind the last answer (Ctrl+O)"), ("tools", "what she can look up"), ("trail", "every step of the last answer"),
            ("morning", "what she did, and what she wants to ask you"), ("auto", "she goes on by herself, in this window"), ("diary", "what she wrote down"),
            ("notes", "your notes: the topics and the doubles"), ("facts", "what's true right now"), ("ideas", "ideas from your chat messages"), ("prompts", "prompts she made from your ideas, ready to copy"), ("homework", "questions she tried again"),
            ("picker", "who picks: MiniMax, Span-02, your own service, Qwen, or two together"), ("ls", "walk through your home folder and pick files for her to learn from"), ("witherstorm", "she learns from your files and turns it into things you can do"), ("backup", "saves your chats and her memory in one zip. You choose where"), ("stack", "what every part of your stack found for the last answer"), ("log", "every step of this chat, with its address"),
            ("undo", "takes back your last correction"), ("history", "this chat so far"), ("search", "find something in your chats with her"),
            ("quit", "leave the chat. She goes on by herself"), ("close", "close everything")]
NIGHT = ("quit", "exit", "q", "auto", "autonomous")


def commands():
    return COMMANDS + [(t.ADDRESS.lower(), t.SAYS) for t in box.TOOLS]


def window_on(UI, quiet=None):
    class Window(UI):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.details, self.last_bar, self.next, self.asked = "", None, "close", False
            self.box = keys.Box(commands())

        def run(self):
            problems = quiet.problems() if quiet else []
            if quiet:
                quiet.off()
            print()
            self.show_header()
            for p in problems:
                print(look.answer(p, "!"))
            page = self.adapter.news() if hasattr(self.adapter, "news") else ""
            if page:
                print("\n" + look.hang("", page))
            self.adapter.new_bar = self._bar
            while True:
                print()
                text = self.box.ask(self._hint()).strip()
                if not text:
                    continue
                try:
                    if self.one(text):
                        return
                except KeyboardInterrupt:
                    if self.last_bar:
                        self.last_bar.finish(ok=False)
                    print(look.answer("Stopped.", "■"))
                except Exception as e:                       # one broken answer never closes the chat
                    print(look.answer(f"That broke ({type(e).__name__}: {str(e)[:160]}). Paste this to Claude.", "✗"))

        def one(self, text):
            """One message or command. True = leave the chat."""
            word = text.lstrip("/") if text.startswith("/") else text
            low = word.lower().strip()
            if low in NIGHT or low == "close":
                self.next = "close" if low == "close" else "night"
                return True
            if low == "details":
                print(look.hang("", self.details) if self.details else look.answer("There's nothing to open yet. Ask her something first."))
                return False
            print(look.you(text) + "\n")
            if low == "picker" and hasattr(self.adapter, "use_picker") and keys.THERE and self.box._screen():
                print(look.answer(who.run(self.adapter) or "Nothing changed."))
            elif re.match(r"ls(?: |$)", low) and text.startswith("/"):
                print(look.answer(self._storm(word[2:].strip(), "ls")))
            elif re.match(r"wither ?storm\b", low) and text.startswith("/"):
                print(look.answer(self._storm(re.sub(r"(?i)^wither ?storm\s*", "", word))))
            elif low == "backup" and keys.THERE and self.box._screen():
                print(look.answer(save.run() or "I didn't make one."))
            elif low == "backup":
                print(look.answer("Type where it goes behind it, like: /backup D:\\backups"))
            elif low.startswith("backup ") and text.startswith("/"):
                print(look.answer(save.typed(word[7:])))
            elif low == "history":
                self.show_history()
            elif low == "search":
                print(look.answer("Type what to look for behind it, like: /search coffee"))
            elif low.startswith("search "):
                self.show_search_results(word[7:].strip())
            else:
                self._chat(word)
            return False

        def _storm(self, dropped, what="run"):
            """/witherstorm, /ls, or one of them with a path behind it. Her code is in wither-storm/, and it's only loaded when you ask for it."""
            if not (keys.THERE and self.box._screen()):
                return "That menu needs a real terminal."
            import sys
            from paths import ROOT
            if str(ROOT / "wither-storm") not in sys.path:
                sys.path.append(str(ROOT / "wither-storm"))
            import M0_menu
            return getattr(M0_menu.Menu(self.adapter), what)(dropped) or "Closed."

        def _bar(self):
            self.last_bar = Live(["route"])
            return self.last_bar

        def _chat(self, text):
            self.last_bar = None
            if not self.conversation_title:
                self.conversation_title = text
            with keys_paused():
                said = "".join(self.adapter.chat(text))
            answer, line, rest = look.fold(said)
            print(look.answer(answer or "..."))
            if line:
                print(look.under(line))
                self.asked = "that's wrong" in colors.strip(rest)
                more = [self.last_bar.kept] if self.last_bar and self.last_bar.kept else []
                self.details = "\n".join(more + ["", rest])
            else:
                self.asked = False

        def _hint(self):
            return "that's right · that's wrong · /details · / for commands" if self.asked else "/details · / for commands" if self.details else "/ for commands"

        # ---------- the other screens ----------
        def show_header(self):
            a = self.adapter
            rows = getattr(getattr(getattr(getattr(a, "brain", None), "h", None), "store", None), "rows", [])
            model = getattr(getattr(a, "config", None), "model_name", "")
            size = model.split(":")[-1].upper() if ":" in model else model
            who = getattr(a, "says_on", "")
            mine = (f"{len(rows):,} of your messages" if rows else "", getattr(a, "notes_line", ""), f"Qwen {size}" if size and "Qwen" not in who else "")
            print(look.welcome(self.label, [" · ".join(x for x in mine if x), who, pink.fit(self.conversation_title or "new chat", 40)]))

        def show_history(self):
            turns = self.adapter.get_recent_turns(10)
            if not turns:
                print(look.answer("This chat is still empty."))
            for t in turns:
                print(look.you(" ".join(str(t.get("user", "")).split())[:200]))
                print(look.answer(" ".join(re.split(r"\n\s*🧵", str(t.get("assistant", "")))[0].split())[:300]) + "\n")

        def show_search_results(self, query):
            found = self.adapter.search_history(query, limit=5)
            print(look.answer(f'{len(found)} from your chats with her, closest to "{query}"' if found else f'Nothing about "{query}" in your chats with her.'))
            for r in found:
                print(look.under(look.soft(f"{r.get('datetime', '')}  ") + " ".join(str(r.get("user", "")).split())[:90]))
                print("     " + look.soft(pink.fit(r.get("assistant", ""), look.width() - 6)))
    return Window


def chooser(back, old):
    """The chat list. back = the chat you came from, so you go straight back into it."""
    def choose(storage):
        if back:
            return back
        try:
            chats = storage.list_all_conversations()
        except Exception:
            chats = []
        if not keys.THERE or not keys.Box([])._screen():
            return old(storage)
        return keys.pick_chat(chats)
    return choose
