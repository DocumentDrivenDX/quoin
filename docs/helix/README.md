# Quoin design documents

Design records for Quoin, governed AI workflows for professional-services work built on
[Batten](https://github.com/DocumentDrivenDX/batten) with Tether as the agent loop. The
prototype is being built; the [implementation plan](04-build/implementation-plan.md#progress) says
what exists. Read the records in authority order.

- **Discover:** [product vision](00-discover/product-vision.md) (mission, personas),
  [foundations assessment](00-discover/technology-assessment-TA-001-batten-and-tether.md) and the
  [praxis capability inventory](00-discover/current-state-inventory-praxis.md).
- **Frame:** [PRD](01-frame/prd.md), [concerns](01-frame/concerns.md),
  [feature registry](01-frame/feature-registry.md) and [feature specs](01-frame/features/).
- **Design:** [architecture](02-design/architecture.md) (including the
  [batten dependency register](02-design/architecture.md#batten-dependency-register): adopted
  batten records, ROADMAP items and batten feature requests with their status), [ADRs](02-design/adr/) and the
  [praxis feature-parity matrix](02-design/solution-designs/SD-001-praxis-feature-parity.md).
- **Test:** [test plan](03-test/test-plan.md).
- **Build:** [implementation plan](04-build/implementation-plan.md), with the prototype
  milestones M0-M8 and tasks K1-K13.
- **Deploy:** [deployment checklist](05-deploy/deployment-checklist.md), with what the first
  deployment still needs and the owner's decisions, and the [runbook](05-deploy/runbook.md).

`python3 scripts/check_docs.py` checks links, ids, frontmatter and traceability.
