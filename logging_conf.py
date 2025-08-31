import logging, logging.handlers, sys

def setup_logging(level="INFO", logfile="arb.log"):
    logger = logging.getLogger()
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    ch = logging.StreamHandler(sys.stdout); ch.setFormatter(fmt); logger.addHandler(ch)
    fh = logging.handlers.RotatingFileHandler(logfile, maxBytes=5_000_000, backupCount=3)
    fh.setFormatter(fmt); logger.addHandler(fh)
