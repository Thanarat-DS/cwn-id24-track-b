# DATA-CARD

Dataset: `bitext/Bitext-customer-support-llm-chatbot-training-dataset` · revision `430d1a89bd93bd1fa23c16f29dd53e73f0087443` · 26,872 rows.
License: CDLA-Sharing-1.0 (as listed on the Hugging Face dataset page).

Selected rows: train 8,000; validation 800.

Counts below are separated by partition.

## train category counts
- ACCOUNT: 1770
- CANCEL: 292
- CONTACT: 635
- DELIVERY: 590
- FEEDBACK: 583
- INVOICE: 635
- ORDER: 1154
- PAYMENT: 598
- REFUND: 882
- SHIPPING: 561
- SUBSCRIPTION: 300

## train intent counts (category/intent)
- ACCOUNT/create_account: 276
- ACCOUNT/delete_account: 304
- ACCOUNT/edit_account: 286
- ACCOUNT/recover_password: 307
- ACCOUNT/registration_problems: 296
- ACCOUNT/switch_account: 301
- CANCEL/check_cancellation_fee: 292
- CONTACT/contact_customer_service: 317
- CONTACT/contact_human_agent: 318
- DELIVERY/delivery_options: 281
- DELIVERY/delivery_period: 309
- FEEDBACK/complaint: 305
- FEEDBACK/review: 278
- INVOICE/check_invoice: 310
- INVOICE/get_invoice: 325
- ORDER/cancel_order: 285
- ORDER/change_order: 296
- ORDER/place_order: 281
- ORDER/track_order: 292
- PAYMENT/check_payment_methods: 307
- PAYMENT/payment_issue: 291
- REFUND/check_refund_policy: 297
- REFUND/get_refund: 290
- REFUND/track_refund: 295
- SHIPPING/change_shipping_address: 274
- SHIPPING/set_up_shipping_address: 287
- SUBSCRIPTION/newsletter_subscription: 300

## val category counts
- ACCOUNT: 178
- CANCEL: 26
- CONTACT: 70
- DELIVERY: 68
- FEEDBACK: 58
- INVOICE: 52
- ORDER: 120
- PAYMENT: 58
- REFUND: 91
- SHIPPING: 53
- SUBSCRIPTION: 26

## val intent counts (category/intent)
- ACCOUNT/create_account: 31
- ACCOUNT/delete_account: 24
- ACCOUNT/edit_account: 24
- ACCOUNT/recover_password: 46
- ACCOUNT/registration_problems: 25
- ACCOUNT/switch_account: 28
- CANCEL/check_cancellation_fee: 26
- CONTACT/contact_customer_service: 33
- CONTACT/contact_human_agent: 37
- DELIVERY/delivery_options: 30
- DELIVERY/delivery_period: 38
- FEEDBACK/complaint: 29
- FEEDBACK/review: 29
- INVOICE/check_invoice: 21
- INVOICE/get_invoice: 31
- ORDER/cancel_order: 32
- ORDER/change_order: 29
- ORDER/place_order: 33
- ORDER/track_order: 26
- PAYMENT/check_payment_methods: 36
- PAYMENT/payment_issue: 22
- REFUND/check_refund_policy: 30
- REFUND/get_refund: 28
- REFUND/track_refund: 33
- SHIPPING/change_shipping_address: 22
- SHIPPING/set_up_shipping_address: 31
- SUBSCRIPTION/newsletter_subscription: 26

## Customer message length

Min 8, mean 46.85, max 92 characters after strip.

## Expected R1–R4 distribution (heuristic)
Assumes valid model JSON and confidence ≥60 for non-money categories; money categories fall under R1 WARN absent confidence ≥75. R4 uses the shared 5-character input threshold; R3 uses the truncated target reply length.
- OK (assuming confidence >= 60): 6853
- WARN (R1; confidence unknown before inference): 1947

Counts cover selected train and validation examples; actual status depends on model confidence and generated reply.
