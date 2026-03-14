# Knowledge Base — Payment Architecture and Business Model

## 1. Document objective

This document describes the main concepts, entities, and flows involved in a payment platform that operates as a PSP and PayFac.

### Objectives

- Document the conceptual payment model
- Describe entities used to represent merchants
- Explain transaction routing
- Document regulatory variations
- Serve as a knowledge base for querying and RAG systems

## 2. Payment ecosystem

A payment transaction involves multiple participants.

### Main actors

- **Cardholder** — customer who makes the payment
- **Merchant** — business that accepts payments
- **PSP** — payment infrastructure provider
- **PayFac** — payment facilitator that enables multiple merchants
- **Acquirer** — institution that connects merchants to card networks
- **Card Network** — card networks such as Visa and Mastercard
- **Issuing Bank** — bank that issued the card

## 3. PSP — Payment Service Provider

A PSP provides technological infrastructure for payment acceptance.

### Responsibilities

- Payment APIs
- Gateway
- Checkout
- Anti-fraud
- Tokenization
- Acquirer integration
- Settlement and reconciliation

The PSP abstracts the complexity of integrations with multiple financial partners.

## 4. PayFac — Payment Facilitator

A model in which a platform allows multiple merchants to operate under its infrastructure.

### Conceptual flow

```text
Customer
  ↓
Merchant
  ↓
PayFac
  ↓
Acquirer
  ↓
Card Network
  ↓
Issuing Bank
```

### Benefits

- Simplified onboarding
- Single integration
- Scalability

## 5. Role of the payment platform

A platform like Mercado Pago acts as:

- PSP
- PayFac
- Payment orchestrator

### Responsibilities

- Capture transactions
- Identify merchant
- Select payment route
- Forward transaction to acquirer or processor
- Manage settlement

## 6. Core model entities

### Main entities

- **Collector**
- **Merchant Account**
- **Merchant Number**
- **Payment Route**

## 7. Collector (internal merchant)

`collectorId` represents the merchant internally.

### Uses

- Merchant identification
- Transaction association
- Payment configuration resolution

## 8. Merchant Account

Identifier used mainly in the PayFac model.

### Types

#### Shared Merchant Account

```text
collectorId
   ↓
Shared Merchant Account
   ↓
Merchant Number
```

#### Dedicated Merchant Account

```text
collectorId
   ↓
Dedicated Merchant Account
   ↓
Merchant Number
```

## 9. Merchant Number

Represents the technical configuration used to process payments.

### Contains

- MID provided by the acquirer
- Processor connection
- Technical parameters
- Supported payment types

Defines how the transaction will be technically processed.

## 10. Merchant Number Pool

Platforms can maintain multiple Merchant Numbers for segmentation:

- POS
- E-commerce
- High risk
- International

Enables scalability and risk control.

## 11. Payment routing resolution

Decision flow before processing a transaction:

```text
Payment Request
      ↓
Resolve collectorId
      ↓
Resolve Merchant Account
      ↓
Resolve Merchant Number
      ↓
Select route
      ↓
Send transaction
```

## 12. Merchant identification

Even with shared infrastructure, the actual merchant must be identifiable.

### Fields used

- Merchant descriptor
- MCC
- Location
- Internal identifier

## 13. Country-specific regulation

Some countries require a dedicated Merchant Account per merchant.

### Reasons

- Compliance
- AML (anti-money laundering)
- Traceability

## 14. Architectural impacts

When each merchant has its own Merchant Account:

- Growth in the number of configurations
- Greater routing complexity
- Need for dynamic lookup

## 15. Payment routing architecture

Modern systems use a routing service.

```text
Payment Request
       ↓
Routing Service
       ↓
Resolve Merchant Account
       ↓
Resolve Merchant Number
       ↓
Select Acquirer
       ↓
Send Transaction
```

## 16. Conceptual data model

Relationship between entities:

```text
Collector
   │
   ├── Merchant Account
   │        │
   │        └── Merchant Number
   │                │
   │                └── Payment Route
   │
   └── Merchant configurations
```

## 17. Complete payment flow

1. Customer initiates payment
2. Merchant sends request
3. Platform identifies merchant
4. Resolves Merchant Account
5. Resolves Merchant Number
6. Sends to acquirer
7. Authorization by issuing bank
8. Capture
9. Clearing
10. Settlement

## 18. Common events in payment systems

### Typical events

- `PaymentCreated`
- `PaymentAuthorized`
- `PaymentDeclined`
- `PaymentCaptured`
- `PaymentSettled`
- `PaymentRefunded`

## 19. Glossary

- **PSP** — Payment Service Provider
- **PayFac** — Payment Facilitator
- **Merchant** — Business
- **Collector** — Internal identifier
- **Merchant Account** — PayFac operational account
- **Merchant Number** — Processing configuration
- **MID** — Identifier provided by the acquirer
- **Acquirer** — Institution that connects merchants to card networks
- **Issuer** — Issuing bank
- **Authorization** — Transaction approval
- **Clearing** — Reconciliation
- **Settlement** — Financial settlement


```
Chargeback: the process by which the cardholder disputes a transaction, causing the issuing bank to reverse the payment and debit the amount from the merchant. There are regulatory deadlines for disputes, usually between 60 and 120 days. The merchant can present evidence to dispute the chargeback.
```

## 20. Architecture diagrams

### Simplified payment platform architecture

```text
                +-------------------+
                |     Merchant      |
                +---------+---------+
                          |
                          v
                +-------------------+
                |    PSP / PayFac   |
                |  (Routing Layer)  |
                +---------+---------+
                          |
                          v
                +-------------------+
                |     Acquirer      |
                +---------+---------+
                          |
                          v
                +-------------------+
                |   Card Network    |
                +---------+---------+
                          |
                          v
                +-------------------+
                |      Issuer       |
                +-------------------+
```

### Internal routing architecture

```text
        Payment Request
              |
              v
       +-------------+
       | Collector   |
       | Resolution  |
       +------+------+
              |
              v
       +-------------+
       | Merchant    |
       | Account     |
       +------+------+
              |
              v
       +-------------+
       | Merchant    |
       | Number      |
       +------+------+
              |
              v
       +-------------+
       | Processing  |
       | Connection  |
       +-------------+
```

## 21. Conclusion

### Key concepts

- PSP provides payment infrastructure
- PayFac enables multiple merchants
- `collectorId` represents the merchant internally
- Merchant Account identifies the merchant in the acquiring context
- Merchant Number defines technical configuration
- Systems use dynamic routing to process payments
- Regulations may require merchant separation
