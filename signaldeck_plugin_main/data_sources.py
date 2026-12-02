"""Reusable transport strategies; sinks own record semantics."""
import asyncio
import json
import logging
import math
import requests
import paho.mqtt.client as mqtt


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Expected positive finite interval/timeout")
    return value


class HttpPollDataSource:
    def __init__(self, config, sink, ctx):
        self.config, self.sink = config, sink
        self.logger = getattr(ctx, "logger", logging.getLogger(__name__))
        self.interval = positive(config["interval_seconds"])
        self.timeout = positive(config.get("timeout_seconds", 5))

    def fetch(self):
        response = requests.get(self.config["url"], headers=self.config.get("headers"),
                                timeout=self.timeout, allow_redirects=False)
        if not 200 <= response.status_code < 300:
            raise ValueError(f"HTTP poll returned {response.status_code}")
        return response.json()

    async def poll_once(self):
        return self.sink(await asyncio.to_thread(self.fetch))

    async def run(self):
        while True:
            try:
                await self.poll_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger.exception("HTTP source poll failed")
            await asyncio.sleep(self.interval)


class HttpPushDataSource:
    def __init__(self, config, sink, ctx):
        ctx.values.registerHttpInput(config["name"], sink,
                                     allow_get=config.get("allow_get", False))

    async def run(self):
        # The HTTP route is owned by ValueProvider, not by a background server.
        await asyncio.Future()


class MqttDataSource:
    def __init__(self, config, sink, ctx):
        self.config, self.sink = config, sink
        self.logger = getattr(ctx, "logger", logging.getLogger(__name__))
        self.topics = config.get("topics") or [config["topic"]]
        self.client = None

    async def run(self):
        client = mqtt.Client()
        self.client = client
        cfg = self.config
        if cfg.get("username") is not None:
            client.username_pw_set(cfg["username"], cfg.get("password"))
        if cfg.get("tls"):
            client.tls_set(ca_certs=cfg.get("ca_certs"))
        client.reconnect_delay_set(1, 120)

        def on_connect(client, userdata, flags, rc, *args):
            if rc == 0:
                for topic in self.topics:
                    client.subscribe(topic, qos=int(cfg.get("qos", 0)))

        def on_message(client, userdata, message):
            try:
                payload = json.loads(message.payload)
                if cfg.get("named_streams", False):
                    self.sink(payload, stream=message.topic)
                else:
                    self.sink(payload)
            except Exception:
                self.logger.exception("MQTT source rejected a message")

        client.on_connect = on_connect
        client.on_message = on_message
        client.connect_async(cfg["host"], int(cfg.get("port", 8883 if cfg.get("tls") else 1883)))
        client.loop_start()
        try:
            await asyncio.Future()
        finally:
            client.disconnect()
            await asyncio.to_thread(client.loop_stop)
