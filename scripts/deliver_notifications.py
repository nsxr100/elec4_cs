"""Inspect the outbox, or deliver pending mail when NOTIFICATION_MAIL_MODE=gmail."""
import os
from dotenv import load_dotenv
from folio.app import create_app
from folio.assessments import expire
from folio.mail_worker import deliver_pending


def main():
    load_dotenv()
    app=create_app({'START_NOTIFICATION_WORKER':False})
    store=app.extensions['assessment_store']
    with store.transaction() as state:
        expire(state)
        counts={}
        for item in state.get('outbox',{}).values():
            counts[item['status']]=counts.get(item['status'],0)+1
    print('Outbox counts:',counts)
    if os.getenv('NOTIFICATION_MAIL_MODE','disabled')!='gmail':
        print('Email delivery disabled. Set NOTIFICATION_MAIL_MODE=gmail to deliver queued notifications.')
        return
    print('Confirmed deliveries:',deliver_pending(store))


if __name__=='__main__':
    main()
