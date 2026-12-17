
import { useEffect, useMemo, useState } from "react";
import {
  Search,
  Plus,
  Package,
  AlertTriangle,
  X,
  Boxes,
  IndianRupee,
  History,
  Pencil,
  Trash2,
  RefreshCw,
} from "lucide-react";
import "./inventory_management.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const emptyProductForm = {
  name: "",
  category_id: "",
  unit: "Piece",
  price: "",
  purchasePrice: "",
  stock: "0",
  minStock: "5",
};

const emptyMovementForm = {
  movement_type: "purchase",
  quantity: "",
  notes: "",
};

function InventoryManagement() {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");

  const [showForm, setShowForm] = useState(false);
  const [showMovementForm, setShowMovementForm] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  const [selectedProduct, setSelectedProduct] = useState(null);
  const [movementHistory, setMovementHistory] = useState([]);

  const [editingProduct, setEditingProduct] = useState(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingMovement, setSavingMovement] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState(emptyProductForm);
  const [movementForm, setMovementForm] = useState(emptyMovementForm);

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    setError("");

    try {
      const [productResponse, categoryResponse] = await Promise.all([
        fetch(`${API_URL}/products/`),
        fetch(`${API_URL}/categories/`),
      ]);

      if (!productResponse.ok || !categoryResponse.ok) {
        throw new Error("Could not load inventory data.");
      }

      const productData = await productResponse.json();
      const categoryData = await categoryResponse.json();

      setProducts(productData);
      setCategories(categoryData);
    } catch (err) {
      setError(err.message || "Could not connect to the backend.");
    } finally {
      setLoading(false);
    }
  }

  function showSuccess(message) {
    setSuccess(message);
    setError("");
  }

  function getCategoryName(categoryId) {
    return (
      categories.find(
        (item) => item.category_id === categoryId
      )?.category_name || "Uncategorized"
    );
  }

  function getStockStatus(product) {
    if (product.stock_quantity === 0) return "Out of Stock";

    if (product.stock_quantity <= product.reorder_level) {
      return "Low Stock";
    }

    return "In Stock";
  }

  const filteredProducts = useMemo(() => {
    return products.filter((product) => {
      const matchesSearch = product.product_name
        .toLowerCase()
        .includes(search.toLowerCase());

      const matchesCategory =
        category === "all" ||
        String(product.category_id) === category;

      return matchesSearch && matchesCategory;
    });
  }, [products, search, category]);

  const totalProducts = products.length;

  const lowStockCount = products.filter(
    (product) =>
      product.stock_quantity > 0 &&
      product.stock_quantity <= product.reorder_level
  ).length;

  const outOfStockCount = products.filter(
    (product) => product.stock_quantity === 0
  ).length;

  const inventoryValue = products.reduce(
    (total, product) =>
      total +
      product.stock_quantity *
        Number(product.purchase_price || 0),
    0
  );

  function openAddForm() {
    setEditingProduct(null);
    setForm(emptyProductForm);
    setError("");
    setSuccess("");
    setShowForm(true);
  }

  function openEditForm(product) {
    setEditingProduct(product);

    setForm({
      name: product.product_name,
      category_id: String(product.category_id),
      unit: product.unit,
      price: String(product.selling_price),
      purchasePrice:
        product.purchase_price == null
          ? ""
          : String(product.purchase_price),
      stock: String(product.stock_quantity),
      minStock: String(product.reorder_level),
    });

    setError("");
    setSuccess("");
    setShowForm(true);
  }

  function closeProductForm() {
    setShowForm(false);
    setEditingProduct(null);
    setForm(emptyProductForm);
    setError("");
  }

  async function saveProduct(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    const sellingPrice = Number(form.price);

    const purchasePrice =
      form.purchasePrice === ""
        ? null
        : Number(form.purchasePrice);

    const initialStock = Number(form.stock);
    const reorderLevel = Number(form.minStock);

    if (!form.name.trim() || !form.category_id || !form.unit.trim()) {
      setError("Please complete all required product details.");
      return;
    }

    if (!Number.isFinite(sellingPrice) || sellingPrice <= 0) {
      setError("Selling price must be greater than zero.");
      return;
    }

    if (
      purchasePrice !== null &&
      (!Number.isFinite(purchasePrice) || purchasePrice < 0)
    ) {
      setError("Purchase price cannot be negative.");
      return;
    }

    if (
      !Number.isInteger(initialStock) ||
      initialStock < 0 ||
      !Number.isInteger(reorderLevel) ||
      reorderLevel < 0
    ) {
      setError("Stock and minimum stock must be whole numbers.");
      return;
    }

    const payload = {
      product_name: form.name.trim(),
      category_id: Number(form.category_id),
      unit: form.unit.trim(),
      selling_price: sellingPrice,
      purchase_price: purchasePrice,
      reorder_level: reorderLevel,
    };

    if (!editingProduct) {
      payload.stock_quantity = initialStock;
    }

    setSaving(true);

    try {
      const url = editingProduct
        ? `${API_URL}/products/${editingProduct.product_id}`
        : `${API_URL}/products/`;

      const response = await fetch(url, {
        method: editingProduct ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not save product."
        );
      }

      await loadData();
      closeProductForm();

      showSuccess(
        editingProduct
          ? "Product updated successfully."
          : "Product added successfully."
      );
    } catch (err) {
      setError(err.message || "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  function openMovement(product) {
    setSelectedProduct(product);
    setMovementForm(emptyMovementForm);
    setError("");
    setSuccess("");
    setShowMovementForm(true);
  }

  // Corrected stock movement function
  async function recordMovement(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (!selectedProduct) {
      setError("Please select a product.");
      return;
    }

    const enteredQuantity = Number(movementForm.quantity);
    const movementType = movementForm.movement_type;

    if (
      !Number.isInteger(enteredQuantity) ||
      enteredQuantity === 0
    ) {
      setError("Enter a non-zero whole-number quantity.");
      return;
    }

    let quantityChange = enteredQuantity;

    if (movementType === "purchase") {
      if (enteredQuantity < 0) {
        setError("Purchase quantity must be positive.");
        return;
      }
    } else if (
      ["sale", "damage", "expired"].includes(movementType)
    ) {
      if (enteredQuantity < 0) {
        setError("Enter a positive quantity for this movement.");
        return;
      }

      quantityChange = -enteredQuantity;
    }

    // Manual adjustment accepts either positive or negative values.
    // Example: +5 increases stock; -3 decreases stock.

    const payload = {
      product_id: selectedProduct.product_id,
      movement_type: movementType,
      quantity_change: quantityChange,
      notes: movementForm.notes.trim() || null,
    };

    setSavingMovement(true);

    try {
      const response = await fetch(
        `${API_URL}/inventory-movements/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not record stock movement."
        );
      }

      setShowMovementForm(false);
      setSelectedProduct(null);
      setMovementForm(emptyMovementForm);

      await loadData();

      showSuccess("Stock movement recorded successfully.");
    } catch (err) {
      setError(err.message || "Could not record stock movement.");
    } finally {
      setSavingMovement(false);
    }
  }

  async function openMovementHistory(product) {
    setSelectedProduct(product);
    setError("");

    try {
      const response = await fetch(
        `${API_URL}/inventory-movements/`
      );

      if (!response.ok) {
        throw new Error("Could not load stock history.");
      }

      const data = await response.json();

      setMovementHistory(
        data.filter(
          (movement) =>
            movement.product_id === product.product_id
        )
      );

      setShowHistory(true);
    } catch (err) {
      setError(err.message || "Could not load stock history.");
    }
  }

  async function deactivateProduct(product) {
    const confirmed = window.confirm(
      `Deactivate "${product.product_name}"? It will no longer appear in the active inventory.`
    );

    if (!confirmed) return;

    setError("");
    setSuccess("");

    try {
      const response = await fetch(
        `${API_URL}/products/${product.product_id}`,
        {
          method: "DELETE",
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not deactivate product."
        );
      }

      await loadData();

      showSuccess("Product deactivated successfully.");
    } catch (err) {
      setError(err.message || "Could not deactivate product.");
    }
  }

  function formatDate(value) {
    if (!value) return "-";

    return new Date(value).toLocaleString("en-IN", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  }

  return (
    <div className="inventory-page">
      <div className="inventory-heading">
        <div>
          <h1>Products & Inventory</h1>
          <p>Manage products, stock levels and inventory movements.</p>
        </div>

        <button
          className="inventory-add-btn"
          onClick={openAddForm}
        >
          <Plus size={17} />
          Add Product
        </button>
      </div>

      {error && (
        <div className="inventory-form-error">
          {error}
        </div>
      )}

      {success && (
        <div className="inventory-success">
          {success}
        </div>
      )}

      <div className="inventory-stats">
        <div className="inventory-stat-card">
          <div className="inventory-stat-icon blue">
            <Package size={21} />
          </div>
          <div>
            <p>Total Products</p>
            <h2>{totalProducts}</h2>
          </div>
        </div>

        <div className="inventory-stat-card">
          <div className="inventory-stat-icon orange">
            <AlertTriangle size={21} />
          </div>
          <div>
            <p>Low Stock</p>
            <h2>{lowStockCount}</h2>
          </div>
        </div>

        <div className="inventory-stat-card">
          <div className="inventory-stat-icon red">
            <Boxes size={21} />
          </div>
          <div>
            <p>Out of Stock</p>
            <h2>{outOfStockCount}</h2>
          </div>
        </div>

        <div className="inventory-stat-card">
          <div className="inventory-stat-icon green">
            <IndianRupee size={21} />
          </div>
          <div>
            <p>Inventory Value</p>
            <h2>
              â‚¹
              {inventoryValue.toLocaleString("en-IN", {
                maximumFractionDigits: 2,
              })}
            </h2>
          </div>
        </div>
      </div>

      <div className="inventory-table-card">
        <div className="inventory-toolbar">
          <div>
            <h2>Product Inventory</h2>
            <p>View and manage your available products.</p>
          </div>

          <div className="inventory-filters">
            <div className="inventory-search">
              <Search size={17} />
              <input
                type="text"
                placeholder="Search products..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="all">All Categories</option>

              {categories.map((item) => (
                <option
                  key={item.category_id}
                  value={String(item.category_id)}
                >
                  {item.category_name}
                </option>
              ))}
            </select>

            <button
              type="button"
              title="Refresh inventory"
              onClick={loadData}
            >
              <RefreshCw size={16} />
            </button>
          </div>
        </div>

        {loading ? (
          <div className="inventory-empty">
            Loading inventory...
          </div>
        ) : filteredProducts.length === 0 ? (
          <div className="inventory-empty">
            No products found.
          </div>
        ) : (
          <div className="inventory-table-wrapper">
            <table className="inventory-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Category</th>
                  <th>Selling Price</th>
                  <th>Available Stock</th>
                  <th>Minimum Stock</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredProducts.map((product) => {
                  const status = getStockStatus(product);

                  return (
                    <tr key={product.product_id}>
                      <td>
                        <div className="inventory-product-name">
                          {product.product_name}
                        </div>
                        <small>{product.unit}</small>
                      </td>

                      <td>
                        {getCategoryName(product.category_id)}
                      </td>

                      <td>
                        â‚¹
                        {Number(
                          product.selling_price
                        ).toFixed(2)}
                      </td>

                      <td>
                        <span className="inventory-quantity">
                          {product.stock_quantity}
                        </span>
                      </td>

                      <td>{product.reorder_level}</td>

                      <td>
                        <span
                          className={`inventory-status ${
                            status === "In Stock"
                              ? "in-stock"
                              : status === "Low Stock"
                              ? "low-stock"
                              : "out-of-stock"
                          }`}
                        >
                          {status}
                        </span>
                      </td>

                      <td>
                        <div className="stock-adjust-controls">
                          <button
                            type="button"
                            onClick={() => openMovement(product)}
                          >
                            <Plus size={13} />
                            Stock
                          </button>

                          <button
                            type="button"
                            onClick={() =>
                              openMovementHistory(product)
                            }
                          >
                            <History size={13} />
                            History
                          </button>

                          <button
                            type="button"
                            title="Edit product"
                            onClick={() => openEditForm(product)}
                          >
                            <Pencil size={13} />
                            Edit
                          </button>

                          <button
                            type="button"
                            title="Deactivate product"
                            onClick={() =>
                              deactivateProduct(product)
                            }
                          >
                            <Trash2 size={13} />
                            Deactivate
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showForm && (
        <div className="inventory-modal-backdrop">
          <div className="inventory-modal">
            <div className="inventory-modal-heading">
              <div>
                <h2>
                  {editingProduct ? "Edit Product" : "Add Product"}
                </h2>
                <p>
                  {editingProduct
                    ? "Update product information."
                    : "Enter the details of your new product."}
                </p>
              </div>

              <button onClick={closeProductForm}>
                <X size={20} />
              </button>
            </div>

            <form onSubmit={saveProduct}>
              <label>Product Name *</label>
              <input
                value={form.name}
                onChange={(e) =>
                  setForm({ ...form, name: e.target.value })
                }
                placeholder="e.g. Amul Milk"
                required
              />

              <div className="inventory-form-grid">
                <div>
                  <label>Category *</label>
                  <select
                    value={form.category_id}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        category_id: e.target.value,
                      })
                    }
                    required
                  >
                    <option value="">Select category</option>

                    {categories.map((item) => (
                      <option
                        key={item.category_id}
                        value={item.category_id}
                      >
                        {item.category_name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label>Unit *</label>
                  <input
                    value={form.unit}
                    onChange={(e) =>
                      setForm({ ...form, unit: e.target.value })
                    }
                    placeholder="Piece, Kg, Litre"
                    required
                  />
                </div>

                <div>
                  <label>Selling Price (â‚¹) *</label>
                  <input
                    type="number"
                    min="0.01"
                    step="0.01"
                    value={form.price}
                    onChange={(e) =>
                      setForm({ ...form, price: e.target.value })
                    }
                    required
                  />
                </div>

                <div>
                  <label>Purchase Price (â‚¹)</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.purchasePrice}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        purchasePrice: e.target.value,
                      })
                    }
                  />
                </div>

                {!editingProduct && (
                  <div>
                    <label>Opening Stock</label>
                    <input
                      type="number"
                      min="0"
                      step="1"
                      value={form.stock}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          stock: e.target.value,
                        })
                      }
                    />
                  </div>
                )}

                <div>
                  <label>Minimum Stock</label>
                  <input
                    type="number"
                    min="0"
                    step="1"
                    value={form.minStock}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        minStock: e.target.value,
                      })
                    }
                  />
                </div>
              </div>

              {editingProduct && (
                <p className="inventory-footnote">
                  To change available stock, use the Stock action
                  after saving.
                </p>
              )}

              <div className="inventory-form-actions">
                <button
                  type="button"
                  className="inventory-cancel-btn"
                  onClick={closeProductForm}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="inventory-add-btn"
                  disabled={saving}
                >
                  {saving
                    ? "Saving..."
                    : editingProduct
                    ? "Save Changes"
                    : "Add Product"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showMovementForm && selectedProduct && (
        <div className="inventory-modal-backdrop">
          <div className="inventory-modal">
            <div className="inventory-modal-heading">
              <div>
                <h2>Record Stock Movement</h2>
                <p>{selectedProduct.product_name}</p>
              </div>

              <button
                onClick={() => setShowMovementForm(false)}
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={recordMovement}>
              <label>Movement Type *</label>

              <select
                value={movementForm.movement_type}
                onChange={(e) =>
                  setMovementForm({
                    ...movementForm,
                    movement_type: e.target.value,
                    quantity: "",
                  })
                }
              >
                <option value="purchase">Purchase / Stock In</option>
                <option value="sale">Sale / Stock Out</option>
                <option value="damage">Damaged Stock</option>
                <option value="expired">Expired Stock</option>
                <option value="adjustment">Manual Adjustment</option>
              </select>

              <label>
                Quantity *{" "}
                {movementForm.movement_type === "adjustment"
                  ? "(use + or -)"
                  : ""}
              </label>

              <input
                type="number"
                step="1"
                min={
                  movementForm.movement_type === "adjustment"
                    ? undefined
                    : "1"
                }
                value={movementForm.quantity}
                onChange={(e) =>
                  setMovementForm({
                    ...movementForm,
                    quantity: e.target.value,
                  })
                }
                placeholder={
                  movementForm.movement_type === "adjustment"
                    ? "Example: 5 or -3"
                    : "Enter quantity"
                }
                required
              />

              <label>Notes</label>

              <input
                value={movementForm.notes}
                onChange={(e) =>
                  setMovementForm({
                    ...movementForm,
                    notes: e.target.value,
                  })
                }
                placeholder="Optional reason or reference"
              />

              <p className="inventory-footnote">
                Current stock: {selectedProduct.stock_quantity}{" "}
                {selectedProduct.unit}
              </p>

              <div className="inventory-form-actions">
                <button
                  type="button"
                  className="inventory-cancel-btn"
                  onClick={() => setShowMovementForm(false)}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="inventory-add-btn"
                  disabled={savingMovement}
                >
                  {savingMovement
                    ? "Saving..."
                    : "Save Movement"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showHistory && selectedProduct && (
        <div className="inventory-modal-backdrop">
          <div className="inventory-modal inventory-history-modal">
            <div className="inventory-modal-heading">
              <div>
                <h2>Stock History</h2>
                <p>{selectedProduct.product_name}</p>
              </div>

              <button onClick={() => setShowHistory(false)}>
                <X size={20} />
              </button>
            </div>

            {movementHistory.length === 0 ? (
              <div className="inventory-empty">
                No stock movements recorded for this product.
              </div>
            ) : (
              <div className="inventory-table-wrapper">
                <table className="inventory-table">
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Change</th>
                      <th>Before</th>
                      <th>After</th>
                      <th>Notes</th>
                      <th>Date</th>
                    </tr>
                  </thead>

                  <tbody>
                    {movementHistory.map((movement) => (
                      <tr key={movement.movement_id}>
                        <td>{movement.movement_type}</td>

                        <td>
                          {movement.quantity_change > 0 ? "+" : ""}
                          {movement.quantity_change}
                        </td>

                        <td>{movement.stock_before}</td>
                        <td>{movement.stock_after}</td>
                        <td>{movement.notes || "-"}</td>
                        <td>{formatDate(movement.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default InventoryManagement;

