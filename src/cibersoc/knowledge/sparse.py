from __future__ import annotations

import math
from typing import Sequence


class CompressedSparseRowMatrix:
    def __init__(
        self,
        dimension: int,
        values: Sequence[float],
        column_indices: Sequence[int],
        row_pointers: Sequence[int],
    ) -> None:
        if dimension <= 0:
            raise ValueError("Matrix dimension must be strictly positive.")
        if len(row_pointers) != dimension + 1:
            raise ValueError("row_pointers must have length dimension + 1.")
        if len(values) != len(column_indices):
            raise ValueError("values and column_indices must have identical lengths.")
        if row_pointers[0] != 0 or row_pointers[-1] != len(values):
            raise ValueError("CSR row_pointers must start at 0 and end at len(values).")
        if any(row_pointers[index] > row_pointers[index + 1] for index in range(dimension)):
            raise ValueError("CSR row_pointers must be monotonically non-decreasing.")
        if any(column_index < 0 or column_index >= dimension for column_index in column_indices):
            raise ValueError("CSR column_indices out of matrix dimension bounds.")
        if any(not math.isfinite(coefficient) or coefficient < 0.0 for coefficient in values):
            raise ValueError("CSR technical coefficients must be finite and non-negative.")
        self.dimension = dimension
        self.values = list(values)
        self.column_indices = list(column_indices)
        self.row_pointers = list(row_pointers)

    @classmethod
    def from_dense(
        cls, dense_rows: Sequence[Sequence[float]], zero_threshold: float = 1e-15
    ) -> CompressedSparseRowMatrix:
        dimension = len(dense_rows)
        if dimension == 0:
            raise ValueError("Dense matrix cannot be empty.")
        values: list[float] = []
        column_indices: list[int] = []
        row_pointers: list[int] = [0]
        for row in dense_rows:
            if len(row) != dimension:
                raise ValueError("Technical coefficient matrix A must be square.")
            for column_index, coefficient in enumerate(row):
                if coefficient < 0.0:
                    raise ValueError("Physical technical coefficients a_ij cannot be negative.")
                if abs(coefficient) > zero_threshold:
                    values.append(float(coefficient))
                    column_indices.append(column_index)
            row_pointers.append(len(values))
        return cls(dimension, values, column_indices, row_pointers)

    @property
    def non_zero_count(self) -> int:
        return len(self.values)

    def multiply_column_vector(self, column_vector: Sequence[float]) -> list[float]:
        if len(column_vector) != self.dimension:
            raise ValueError("Column vector dimension does not match CSR matrix.")
        result = [0.0] * self.dimension
        for row_index in range(self.dimension):
            row_sum = 0.0
            for ptr in range(self.row_pointers[row_index], self.row_pointers[row_index + 1]):
                row_sum += self.values[ptr] * column_vector[self.column_indices[ptr]]
            result[row_index] = row_sum
        return result

    def multiply_row_vector(self, row_vector: Sequence[float]) -> list[float]:
        if len(row_vector) != self.dimension:
            raise ValueError("Row vector dimension does not match CSR matrix.")
        result = [0.0] * self.dimension
        for row_index in range(self.dimension):
            multiplier = row_vector[row_index]
            if multiplier == 0.0:
                continue
            for ptr in range(self.row_pointers[row_index], self.row_pointers[row_index + 1]):
                result[self.column_indices[ptr]] += multiplier * self.values[ptr]
        return result

    def estimate_spectral_radius(self, max_iterations: int = 200, tolerance: float = 1e-9) -> float:
        unit_vector = [1.0 / math.sqrt(self.dimension)] * self.dimension
        eigenvalue_estimate = 0.0
        for _ in range(max_iterations):
            image_vector = self.multiply_column_vector(unit_vector)
            euclidean_norm = math.sqrt(sum(component * component for component in image_vector))
            if euclidean_norm == 0.0:
                return 0.0
            next_vector = [component / euclidean_norm for component in image_vector]
            vector_delta = max(abs(next_vector[i] - unit_vector[i]) for i in range(self.dimension))
            if vector_delta < tolerance and abs(euclidean_norm - eigenvalue_estimate) < tolerance:
                return euclidean_norm
            unit_vector = next_vector
            eigenvalue_estimate = euclidean_norm
        return eigenvalue_estimate
