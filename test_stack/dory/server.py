"""Runs Dory while a test needs it, and always stops it afterwards. Only this PC can reach it."""
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

from fixed_tests.score_coding import ModelError
from test_stack.dory import HOME, MODEL, SERVER

PORT = 8099


class Dory:
    def __init__(self, loops=2, thinking=False, server=SERVER, model=MODEL, port=PORT, wait=240, seed=1):
        self.seed = seed
        self.loops, self.thinking, self.port, self.wait = loops, thinking, port, wait
        self.cmd = [str(server), "-m", str(model), "--alias", "dory", "--host", "127.0.0.1", "--port", str(port), "-ngl", "999",
                    "--ctx-size", "16384", "--parallel", "1", "--batch-size", "512", "--ubatch-size", "512",
                    "--flash-attn", "on", "--no-context-shift", "--jinja", "--reasoning", "on" if thinking else "off",
                    "--override-kv", f"dory2.num_loops=int:{loops},dory2.recurrent_kv_cache_mode=str:per_loop"]
        self.name = f"dory2-4b · {loops} loop{'s' if loops > 1 else ''}{' + thinking' if thinking else ''}"
        self.proc, self.log = None, HOME / "server.log"

    # ---------- start and stop ----------
    def __enter__(self):
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.out = open(self.log, "w")
        libs = os.path.dirname(self.cmd[0]) + ":" + os.environ.get("LD_LIBRARY_PATH", "")
        self.proc = subprocess.Popen(self.cmd, stdout=self.out, stderr=subprocess.STDOUT, env={**os.environ, "LD_LIBRARY_PATH": libs})
        end = time.time() + self.wait
        while time.time() < end:
            if self.proc.poll() is not None:
                self._fail("Dory closed while starting")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=3) as r:
                    if r.status == 200:
                        return self
            except OSError:
                pass
            time.sleep(0.5)
        self._fail("Dory took too long to start")

    def _fail(self, why):
        self.__exit__()
        tail = "\n   ".join(self.log.read_text(errors="replace").splitlines()[-10:])
        raise ModelError(f"{why}. Last lines of {self.log}:\n   {tail}")

    def __exit__(self, *_):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.out.close()

    # ---------- asking ----------
    def ask(self, messages, schema=None):
        body = {"model": "dory", "messages": messages, "max_tokens": 9000 if self.thinking else 1500, "seed": self.seed,
                "chat_template_kwargs": {"enable_thinking": self.thinking}}
        # NVIDIA's settings for thinking. Without thinking: no randomness, the same as the Qwen test.
        body |= {"temperature": 1.0, "top_p": 0.95, "top_k": 0, "min_p": 0} if self.thinking else {"temperature": 0}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                d = json.load(r)
            return d["choices"][0]["message"].get("content") or "", (d.get("usage") or {}).get("total_tokens", 0)
        except urllib.error.HTTPError as e:
            raise ModelError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:200]}")
        except (OSError, ValueError, KeyError, IndexError) as e:
            raise ModelError(str(e)[:200])

    def chat_json(self, messages, schema, max_tokens=120, temperature=0.0):
        """Same shape as Winter's own model, so Dory can stand in for it later."""
        return self.ask(messages, schema)[0]


def free_gpu():
    """Ask Ollama to let go of the GPU. It loads its model again the next time you use Winter."""
    try:
        import ollama
        c = ollama.Client(timeout=10)
        for m in c.ps().models:
            c.generate(model=m.model, prompt="", keep_alive=0)
    except Exception:
        pass
