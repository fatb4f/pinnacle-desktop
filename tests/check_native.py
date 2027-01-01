from desktop_native import TelemetryEngine
engine=TelemetryEngine()
for call in [lambda:engine.record_signal(b'{"kind":"window.focused","window_id":2,"title":"x"}'),
             lambda:engine.record_event("received", 1, 3),
             lambda:engine.record_event("closed", 0, 2)]:
    try: call()
    except ValueError: pass
    else: raise AssertionError("invalid record accepted")
engine.record_signal(b'{"kind":"window.focused","window_id":2}')
engine.shutdown()
engine.shutdown()
try: engine.record_signal(b'{"kind":"window.focused","window_id":2}')
except RuntimeError: pass
else: raise AssertionError("emission after shutdown accepted")
print("PyO3 rejection and shutdown checks passed")
