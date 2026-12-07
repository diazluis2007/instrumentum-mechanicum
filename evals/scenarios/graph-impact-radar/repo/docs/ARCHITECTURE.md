# Architecture

[fl:e1c001] order.create_flow: POST /orders → stored order or ValueError
  trigger: POST /orders · spans: e1a003 -> e1a001 · output: order id · verification: tests/test_orders.sh · requirement: e1b001
