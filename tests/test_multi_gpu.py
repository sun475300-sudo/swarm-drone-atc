"""다중 GPU APF 분배와 CPU 대체 동작 테스트."""
from unittest import mock

import numpy as np
import pytest

from simulation.apf_engine.multi_gpu import get_gpu_count, multi_gpu_batch_compute


class TestMultiGPU:
    def test_gpu_count_non_negative(self) -> None:
        assert get_gpu_count() >= 0

    def test_empty_input_returns_empty(self) -> None:
        result = multi_gpu_batch_compute([], {})
        assert result == {}

    def test_basic_computation(self) -> None:
        torch = pytest.importorskip("torch")
        from simulation.apf_engine.apf import APFState
        states = [
            APFState(position=np.array([0, 0, 0], dtype=float),
                     velocity=np.array([0, 0, 0], dtype=float),
                     drone_id="d1"),
            APFState(position=np.array([5000, 5000, 0], dtype=float),
                     velocity=np.array([0, 0, 0], dtype=float),
                     drone_id="d2"),
        ]
        goals = {
            "d1": np.array([10, 0, 0], dtype=float),
            "d2": np.array([5000, 5000, 0], dtype=float),
        }
        # Force CPU to avoid CUDA compatibility issues
        with mock.patch.object(torch.cuda, "is_available", return_value=False):
            result = multi_gpu_batch_compute(states, goals)
        assert "d1" in result
        assert result["d1"].shape == (3,)
        # force should point toward goal (positive x)
        assert result["d1"][0] > 0
