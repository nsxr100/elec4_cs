"""Durable outbox delivery. Claim before sending; uncertain requests never auto-retry."""
import logging
import os
import threading
import time
from .assessments import expire
from .integrations import send_gmail
from .repository import StorageError


def deliver_pending(store, limit=50):
    with store.transaction() as state:
        expire(state)
    if os.getenv('NOTIFICATION_MAIL_MODE','disabled')!='gmail':
        return 0
    delivered=0
    for _ in range(limit):
        with store.transaction() as state:
            expire(state)
            item=next((dict(x) for x in state.get('outbox',{}).values() if x['status']=='pending'),None)
            if item:
                state['outbox'][item['id']].update(status='sending',claimed=time.time())
        if not item:
            break
        try:
            provider_id=send_gmail(item)
            status='sent';delivered+=1
        except StorageError:
            provider_id=None;status='uncertain'
        with store.transaction() as state:
            state['outbox'][item['id']].update(status=status,provider_id=provider_id,finished=time.time())
    return delivered


def start_worker(store):
    stop=threading.Event()
    def work():
        while not stop.wait(15):
            try:
                deliver_pending(store)
            except Exception:
                # No provider body, credentials or student data in logs.
                logging.getLogger(__name__).warning('Notification worker unavailable; queued messages are retained.')
    thread=threading.Thread(target=work,name='folio-notifications',daemon=True)
    thread.start()
    return stop
