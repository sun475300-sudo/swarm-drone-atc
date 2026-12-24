"""실제 시뮬레이터 실행 전 과정 점검."""
from __future__ import annotations

from pathlib import Path

import pytest

from simulation.simulator import SwarmSimulator

_ROOT = str(Path(__file__).parent.parent)


pytestmark = pytest.mark.e2e


@pytest.fixture
def config_path():
    """Return path to default config."""
    config_file = Path(_ROOT) / "config" / "default_simulation.yaml"
    if not config_file.exists():
        pytest.skip("Config file not found")
    return str(config_file)


class TestE2EWithRealSimulation:
    """Tests that run actual simulator to verify full pipeline."""

    def test_full_simulation_pipeline(self, config_path):
        """Test: Full end-to-end with real simulator.

        Runs complete simulation pipeline:
        1. Create SwarmSimulator
        2. Run 5-second simulation with 8 drones
        3. Verify all outputs are valid
        4. Check simulation runs without error
        """
        scenario_cfg = {"drones": {"default_count": 8}}
        sim = SwarmSimulator(
            config_path=config_path,
            scenario_cfg=scenario_cfg,
            seed=999,
        )

        # Run simulation (drones are spawned during run())
        result = sim.run(duration_s=5.0)

        # Verify result
        assert result is not None
        result_dict = result.to_dict()
        assert "collision_count" in result_dict
        assert "n_drones" in result_dict
        assert result_dict["n_drones"] == 8

        # Verify drones exist after simulation
        assert len(sim._drones) == 8

        # Verify drones have valid state
        for did, drone in sim._drones.items():
            assert drone.position is not None
            assert len(drone.position) == 3
            # All positions should be within or near airspace bounds
            assert -15000 <= drone.position[0] <= 15000
            assert -15000 <= drone.position[1] <= 15000
            assert 0 <= drone.position[2] <= 200

    def test_simulation_result_completeness(self, config_path):
        """Test: Verify SimulationResult contains all expected fields.

        Ensures the result dict has all KPIs.
        """
        scenario_cfg = {"drones": {"default_count": 5}}
        sim = SwarmSimulator(
            config_path=config_path,
            scenario_cfg=scenario_cfg,
            seed=777,
        )

        result = sim.run(duration_s=2.0)
        result_dict = result.to_dict()

        # Check presence of key metrics
        expected_keys = [
            "collision_count",
            "near_miss_count",
            "conflicts_total",
            "advisories_issued",
            "conflict_resolution_rate_pct",
            "seed",
            "scenario",
            "duration_s",
            "n_drones",
        ]

        for key in expected_keys:
            assert key in result_dict, f"Missing key: {key}"
            assert result_dict[key] is not None


class TestParametrized:
    """Parametrized tests for various scenarios."""

    @pytest.mark.parametrize("drone_count", [3, 5, 10])
    def test_various_drone_counts(self, config_path, drone_count):
        """Test simulator with various drone counts.

        Verifies scalability up to 10 drones in quick test.
        """
        scenario_cfg = {"drones": {"default_count": drone_count}}
        sim = SwarmSimulator(
            config_path=config_path,
            scenario_cfg=scenario_cfg,
            seed=42,
        )

        result = sim.run(duration_s=2.0)
        assert result.n_drones == drone_count

    @pytest.mark.parametrize("seed", [42, 123, 456])
    def test_determinism_with_seed(self, config_path, seed):
        """Test that same seed produces consistent results.

        Runs same config twice with same seed,
        verifies collision counts match.
        """
        results = []
        for _ in range(2):
            scenario_cfg = {"drones": {"default_count": 5}}
            sim = SwarmSimulator(
                config_path=config_path,
                scenario_cfg=scenario_cfg,
                seed=seed,
            )
            result = sim.run(duration_s=2.0)
            results.append(result)

        # Both runs should have same collision count
        assert results[0].collision_count == results[1].collision_count
