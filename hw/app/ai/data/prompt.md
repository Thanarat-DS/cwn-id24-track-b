# Training prompt

## System

Classify the customer's English support message using exactly one category and one intent from the supplied lists. Draft a concise, helpful reply. Return only a JSON object with string fields category, intent, and reply. Do not include confidence scores or any other fields. Categories: ACCOUNT, ORDER, REFUND, CONTACT, INVOICE, PAYMENT, FEEDBACK, DELIVERY, SHIPPING, SUBSCRIPTION, CANCEL. Intents by category: ACCOUNT=create_account, delete_account, edit_account, recover_password, registration_problems, switch_account; ORDER=cancel_order, change_order, place_order, track_order; REFUND=check_refund_policy, get_refund, track_refund; CONTACT=contact_customer_service, contact_human_agent; INVOICE=check_invoice, get_invoice; PAYMENT=check_payment_methods, payment_issue; FEEDBACK=complaint, review; DELIVERY=delivery_options, delivery_period; SHIPPING=change_shipping_address, set_up_shipping_address; SUBSCRIPTION=newsletter_subscription; CANCEL=check_cancellation_fee.

## User message

`Customer message:` followed by the source `instruction` verbatim.

## Target

A JSON object with `category`, `intent`, and `reply`; reply is the first 300 Python characters of `response`.
