"""
Tests for restocking API endpoints.
"""
import pytest
from datetime import datetime


class TestRestockRecommendationsEndpoint:
    """Test suite for the restocking recommendations endpoint."""

    def test_get_recommendations(self, client):
        """Test getting restocking recommendations."""
        response = client.get("/api/restocking/recommendations")
        assert response.status_code == 200

        data = response.json()
        assert "budget_ceiling" in data
        assert "candidates" in data
        assert isinstance(data["candidates"], list)

    def test_budget_ceiling_is_positive(self, client):
        """Test that the budget ceiling is a positive number."""
        response = client.get("/api/restocking/recommendations")
        data = response.json()

        assert data["budget_ceiling"] > 0

    def test_candidates_structure(self, client):
        """Test that each candidate has the expected fields."""
        response = client.get("/api/restocking/recommendations")
        data = response.json()

        assert len(data["candidates"]) > 0

        candidate = data["candidates"][0]
        assert "item_sku" in candidate
        assert "item_name" in candidate
        assert "trend" in candidate
        assert "current_demand" in candidate
        assert "forecasted_demand" in candidate
        assert "demand_gap" in candidate
        assert "unit_cost" in candidate
        assert "recommended_quantity" in candidate
        assert "estimated_cost" in candidate

    def test_candidates_only_include_positive_demand_gap(self, client):
        """Test that only items with growing demand are recommended."""
        response = client.get("/api/restocking/recommendations")
        data = response.json()

        for candidate in data["candidates"]:
            assert candidate["demand_gap"] > 0
            assert candidate["demand_gap"] == (
                candidate["forecasted_demand"] - candidate["current_demand"]
            )

    def test_decreasing_trend_item_excluded(self, client):
        """Test that a decreasing-trend item with no demand gap is excluded."""
        response = client.get("/api/restocking/recommendations")
        data = response.json()

        skus = [c["item_sku"] for c in data["candidates"]]
        assert "MTR-304" not in skus

    def test_candidates_sorted_by_trend_then_gap(self, client):
        """Test that increasing-trend items are ranked before others, then by gap descending."""
        response = client.get("/api/restocking/recommendations")
        candidates = response.json()["candidates"]

        sort_keys = [(c["trend"] != "increasing", -c["demand_gap"]) for c in candidates]
        assert sort_keys == sorted(sort_keys)

    def test_estimated_cost_calculation(self, client):
        """Test that estimated cost equals demand gap times unit cost."""
        response = client.get("/api/restocking/recommendations")
        data = response.json()

        for candidate in data["candidates"]:
            expected_cost = candidate["demand_gap"] * candidate["unit_cost"]
            assert abs(candidate["estimated_cost"] - expected_cost) < 0.01


class TestSubmitRestockOrderEndpoint:
    """Test suite for submitting a restocking order."""

    def test_submit_restock_order(self, client):
        """Test submitting a restocking order returns an Order-shaped response."""
        payload = {
            "budget": 1000,
            "items": [
                {"item_sku": "WDG-001", "item_name": "Industrial Widget Type A", "quantity": 50, "unit_cost": 18.50}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 200

        order = response.json()
        assert "id" in order
        assert "order_number" in order
        assert order["status"] == "Submitted"
        assert order["customer"] == "Internal Restocking"
        assert len(order["items"]) == 1
        assert order["items"][0]["sku"] == "WDG-001"
        assert order["items"][0]["quantity"] == 50
        assert order["items"][0]["unit_price"] == 18.50

    def test_submit_restock_order_lead_time(self, client):
        """Test that expected delivery is exactly 14 days after order date."""
        payload = {
            "budget": 500,
            "items": [
                {"item_sku": "FLT-405", "item_name": "Oil Filter Cartridge", "quantity": 10, "unit_cost": 9.75}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        order = response.json()

        order_date = datetime.fromisoformat(order["order_date"])
        expected_delivery = datetime.fromisoformat(order["expected_delivery"])
        assert (expected_delivery - order_date).days == 14

    def test_submit_restock_order_recomputes_total(self, client):
        """Test that total_value is recomputed server-side, not trusted from the client."""
        payload = {
            "budget": 999999,
            "items": [
                {"item_sku": "GSK-203", "item_name": "High-Temperature Gasket", "quantity": 10, "unit_cost": 22.00}
            ]
        }
        response = client.post("/api/restocking/orders", json=payload)
        order = response.json()

        assert abs(order["total_value"] - 220.00) < 0.01

    def test_submit_restock_order_empty_items(self, client):
        """Test that an empty items list still succeeds with zero total."""
        payload = {"budget": 0, "items": []}
        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 200

        order = response.json()
        assert order["items"] == []
        assert order["total_value"] == 0

    def test_submitted_order_appears_in_orders_list(self, client):
        """Test that a submitted restocking order is visible via GET /api/orders."""
        payload = {
            "budget": 500,
            "items": [
                {"item_sku": "BRG-102", "item_name": "Steel Bearing Assembly", "quantity": 2, "unit_cost": 45.00}
            ]
        }
        submit_response = client.post("/api/restocking/orders", json=payload)
        new_order_number = submit_response.json()["order_number"]

        orders_response = client.get("/api/orders")
        order_numbers = [order["order_number"] for order in orders_response.json()]
        assert new_order_number in order_numbers
