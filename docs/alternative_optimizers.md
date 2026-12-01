# Alternative optimizer notes

These are research ideas from the project's loose `docs/text` notes. They are **not** current requirements or implemented features. The working system uses NSGA-II because the project proposal asks for a multi-objective evolutionary prototype.

- **Mixed-integer optimization:** A sufficiently complete piecewise-linear formulation could search bracket and contribution constraints with an exact solver. The current investment and tax simulations would first need a faithful mathematical formulation; optimality would apply only to that formulation.
- **Reinforcement learning:** Sequential decisions could be explored if the project later adds multi-year states, actions, and validated rewards. It is not needed for the current one-year static search.
- **Bayesian optimization:** A surrogate could reduce evaluation calls if the tax and investment calculations become expensive. It would still need feasibility handling and validation against the deterministic engines.

These options can be compared only after the objective, constraints, and tax scope are fixed and an evaluation budget is defined.
