# SignalDeck Main Plugins

This repository contains the main plugins for the SignalDeck framework.

The ScriptProcessor shows independent in-memory runs of each named script,
including their start time, status, launch variables and recent output. Each
active run has its own Stop button; starting another instance does not replace
an existing one. Finished runs are retained only in a bounded runtime history
and are not restarted when SignalDeck restarts. Requires the matching
concurrent-run version of `signaldeck-sdk`.



## Installation

```bash
pip install signaldeck-plugin-main


Entwicklung:
 ```
 py -m pip install -e . --config-settings editable_mode=compat
 ```

## DummyData: synthetic full-day history

The `signaldeck_plugin_main.processors.dummy_data.data.Data` processor
can simulate measurements throughout a day. The feature is opt-in; existing
configurations continue returning scalar values from `hist()`.

Example `config.hist`:

```json
{
  "hist": {
    "temp_garten": {
      "type": "asc",
      "perDay": 0.35,
      "interval_minutes": 30,
      "variation": 2.0
    }
  }
}
```

When `hist("temp_garten", days=1, fullDay=True)` is called, the
processor returns a Pandas Series with a `DatetimeIndex` and 48
measurements for yesterday, at intervals of 30 minutes. For the current
day (`days=0`), only samples up to the current time are returned.

- `interval_minutes`: integer from 1 to 1440 that evenly divides 1440.
  Required for opting into full-day series.
- `variation`: optional nonnegative amplitude of a reproducible daily
  sine curve, in the same unit as the simulated value. Minimum at 03:00,
  maximum at 15:00 (relative to local wall time). Defaults to zero.
- `type` and `perDay`: retain the existing history trend semantics.

The original single-value result is retained for `fullDay=False`, for
`first=True`/`last=True`, and if no `interval_minutes` is configured.
Daily samples are deterministic for the same reference time and value.
These data are *synthetic*, not sensor measurements.

## HTTP record inputs and publishing

Configure `signaldeck_plugin_main.processors.http.http_poller.HttpPoller` (GET, url, interval_seconds, timeout_seconds, optional headers) or `signaldeck_plugin_main.processors.http.http_receiver.HttpReceiver` (POST to /http/<name>, using export.http entries; optional allow_get). Both use the same mapping list: name, jsonPath, type (date, float, int, bool, string), optional date_format (ISO by default, ts for epoch seconds) and timezone. A date field is required; jsonPath "now" is explicitly opt-in. Records are passed to PersistData, with optional cacheSize, persist and export. By default duplicate and older timestamps are ignored; set ignore_old_records=false to override. Required fields are the default. Set `required: false` to omit a missing field; optional fields can also set `ignore_invalid: true` to omit conversion errors. Ambiguous JSONPath matches are always rejected. Subclasses may override `map_payload`, `enrich_record`, `validate_record` (return false to ignore a record), and `on_record_saved`. Derived fields are added before validation and persistence; the timestamp and stale-record check remain shared.

Publisher types http and mqtt are registered through the plugin. Configure under export.publish: name, type, interval_seconds, values (output key to exported alias), config (HTTP url/headers/timeout_seconds or MQTT host/port/topic/qos/retain/username/password/tls/ca_certs/timeout_seconds). Dates serialize as ISO 8601 with offsets; naive dates use config.timezone (default Europe/Berlin). Export the source date explicitly to retain measurement time. HTTP receivers are unauthenticated at application level; use a trusted network or authenticated reverse proxy.

### Reusable sources

Use source.type http_poll, http_push or mqtt and input raw or record with any opt-in RecordInput processor. Transport configuration belongs under source.config. HTTP push uses config.name as the /http endpoint, not export.http. MQTT config supports topic or topics, and named_streams=true for processors that accept stream names. Record input uses record_fields (name/type/required), falling back to the raw mapping's output schema; derived fields must be included explicitly or supplied by an override. Raw input runs mapping and enrichment; record input skips both, deserializes and validates, then uses the same persistence path. Existing multi-topic mqtt_subscriber is unchanged.
