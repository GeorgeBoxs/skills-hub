"""Inert debt-scanner fixture. No payment SDK, credentials or network calls."""


def payment_preview():
    # TODO: demonstrate an unfinished integration without submitting a payment.
    return {"status": "simulation"}
