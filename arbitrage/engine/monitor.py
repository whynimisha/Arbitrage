import time, logging
from concurrent.futures import ThreadPoolExecutor
log = logging.getLogger(__name__)

def run_monitor(fetch_fn, build_df_fn, strategy, period="5d", interval="1m", poll_sec=30):
    while True:
        try:
            df = build_df_fn()           # returns prepared df with z & gap_bps
            z = df["z"].iloc[-1]; gap = df["gap_bps"].iloc[-1]
            if abs(z) >= strategy.z_entry and gap >= strategy.cost:
                side = "BUY A/SELL B" if z <= -strategy.z_entry else "SELL A/BUY B"
                log.info("ALERT: z=%.2f gap=%dbps -> %s", z, gap, side)
            else:
                log.info("z=%.2f gap=%dbps (needs %.1f, %d)", z, gap, strategy.z_entry, strategy.cost)
            time.sleep(poll_sec)
        except KeyboardInterrupt:
            log.info("Stopped."); break
        except Exception as e:
            log.exception("monitor error: %s", e); time.sleep(5)
