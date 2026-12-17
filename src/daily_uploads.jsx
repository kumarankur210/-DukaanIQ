
import { useState } from "react";
import {
  Upload,
  FileText,
  Trash2,
  Plus,
  CheckCircle,
  XCircle,
  RefreshCw,
} from "lucide-react";

import "./daily_uploads.css";

const API_BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

function DailyUploadsPage() {
  const [file, setFile] = useState(null);
  const [documentType, setDocumentType] = useState("purchase");
  const [uploadId, setUploadId] = useState(null);
  const [preview, setPreview] = useState(null);

  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  // --------------------------------------------------
  // FILE SELECTION
  // --------------------------------------------------

  function handleFileChange(event) {
    const selectedFile = event.target.files?.[0];

    setError("");
    setMessage("");

    if (!selectedFile) {
      setFile(null);
      return;
    }

    if (!selectedFile.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a PDF file.");
      setFile(null);
      event.target.value = "";
      return;
    }

    if (selectedFile.size > 10 * 1024 * 1024) {
      setError("File size cannot exceed 10 MB.");
      setFile(null);
      event.target.value = "";
      return;
    }

    setFile(selectedFile);
  }

  // --------------------------------------------------
  // UPLOAD PDF
  // --------------------------------------------------

  async function uploadPDF() {
    if (!file) {
      setError("Please select a PDF file first.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const formData = new FormData();

      formData.append("file", file);
      formData.append("document_type", documentType);

      const response = await fetch(`${API_BASE}/uploads/pdf`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to process the PDF."
        );
      }

      setUploadId(data.upload_id);

      setPreview({
        ...data.preview,
        items: (data.preview?.items || []).map((item) => ({
          ...item,
          quantity: String(item.quantity ?? ""),
          unit_price: String(item.unit_price ?? ""),
          discount: String(item.discount ?? "0.00"),
          line_total:
            item.line_total === null || item.line_total === undefined
              ? ""
              : String(item.line_total),
        })),
        total_amount: String(data.preview?.total_amount ?? "0.00"),
      });

      setMessage(
        "PDF processed. Review and correct the extracted information."
      );
    } catch (err) {
      setError(err.message || "Upload failed.");
    } finally {
      setLoading(false);
    }
  }

  // --------------------------------------------------
  // UPDATE DOCUMENT DETAILS
  // --------------------------------------------------

  function updatePreview(field, value) {
    setPreview((prev) => ({
      ...prev,
      [field]: value,
    }));
  }

  // --------------------------------------------------
  // UPDATE PRODUCT ROW
  // --------------------------------------------------

  function updateItem(index, field, value) {
    setPreview((prev) => {
      const updatedItems = [...prev.items];

      const updatedItem = {
        ...updatedItems[index],
        [field]: value,
      };

      if (["quantity", "unit_price", "discount"].includes(field)) {
        const quantity = Number(updatedItem.quantity);
        const unitPrice = Number(updatedItem.unit_price);
        const discount = Number(updatedItem.discount || 0);

        if (
          Number.isInteger(quantity) &&
          quantity > 0 &&
          Number.isFinite(unitPrice) &&
          unitPrice >= 0 &&
          Number.isFinite(discount) &&
          discount >= 0
        ) {
          const gross = quantity * unitPrice;

          const net =
            prev.document_type === "sales"
              ? gross - discount
              : gross;

          updatedItem.line_total =
            net >= 0 ? net.toFixed(2) : "";
        } else {
          updatedItem.line_total = "";
        }
      }

      updatedItems[index] = updatedItem;

      return {
        ...prev,
        items: updatedItems,
      };
    });
  }

  // --------------------------------------------------
  // ADD PRODUCT ROW
  // --------------------------------------------------

  function addItem() {
    setPreview((prev) => ({
      ...prev,
      items: [
        ...prev.items,
        {
          product_name: "",
          quantity: "1",
          unit_price: "0.00",
          discount: "0.00",
          line_total: "0.00",
        },
      ],
    }));
  }

  // --------------------------------------------------
  // REMOVE PRODUCT ROW
  // --------------------------------------------------

  function removeItem(index) {
    setPreview((prev) => ({
      ...prev,
      items: prev.items.filter((_, i) => i !== index),
    }));
  }

  // --------------------------------------------------
  // VALIDATE PREVIEW
  // --------------------------------------------------

  function validatePreview() {
    if (!preview.document_number?.trim()) {
      return "Document number is required.";
    }

    if (!preview.document_date) {
      return "Document date is required.";
    }

    if (
      preview.document_type === "purchase" &&
      !preview.supplier_name?.trim()
    ) {
      return "Supplier name is required for purchase invoices.";
    }

    const totalAmount = Number(preview.total_amount);

    if (!Number.isFinite(totalAmount) || totalAmount <= 0) {
      return "Document total must be greater than zero.";
    }

    if (!preview.items.length) {
      return "Add at least one product.";
    }

    for (let i = 0; i < preview.items.length; i++) {
      const item = preview.items[i];

      if (!item.product_name?.trim()) {
        return `Product name is missing in row ${i + 1}.`;
      }

      const quantity = Number(item.quantity);
      const unitPrice = Number(item.unit_price);
      const discount = Number(item.discount || 0);
      const lineTotal = Number(item.line_total);

      if (!Number.isInteger(quantity) || quantity <= 0) {
        return `Enter a valid whole-number quantity in row ${i + 1}.`;
      }

      if (!Number.isFinite(unitPrice) || unitPrice < 0) {
        return `Enter a valid unit price in row ${i + 1}.`;
      }

      if (!Number.isFinite(discount) || discount < 0) {
        return `Enter a valid discount in row ${i + 1}.`;
      }

      if (discount > quantity * unitPrice) {
        return `Discount cannot exceed the gross amount in row ${i + 1}.`;
      }

      if (!Number.isFinite(lineTotal) || lineTotal <= 0) {
        return `Enter a valid line total in row ${i + 1}.`;
      }
    }

    return null;
  }

  // --------------------------------------------------
  // CONFIRM DOCUMENT
  // --------------------------------------------------

  async function confirmUpload() {
    if (!uploadId || !preview) {
      setError("No pending document found.");
      return;
    }

    const validationError = validatePreview();

    if (validationError) {
      setError(validationError);
      return;
    }

    setConfirming(true);
    setError("");
    setMessage("");

    try {
      const payload = {
        document_type: preview.document_type,
        document_number: preview.document_number.trim(),
        document_date: preview.document_date,
        supplier_name: preview.supplier_name?.trim() || null,
        total_amount: Number(preview.total_amount).toFixed(2),
        items: preview.items.map((item) => ({
          product_name: item.product_name.trim(),
          quantity: Number(item.quantity),
          unit_price: Number(item.unit_price).toFixed(2),
          discount: Number(item.discount || 0).toFixed(2),
          line_total: Number(item.line_total).toFixed(2),
        })),
      };

      const response = await fetch(
        `${API_BASE}/uploads/confirm/${uploadId}`,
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
          data.detail || "Unable to confirm this document."
        );
      }

      setMessage(data.message || "Document confirmed successfully.");

      setFile(null);
      setPreview(null);
      setUploadId(null);
    } catch (err) {
      setError(err.message || "Confirmation failed.");
    } finally {
      setConfirming(false);
    }
  }

  // --------------------------------------------------
  // CANCEL PENDING DOCUMENT
  // --------------------------------------------------

  async function cancelUpload() {
    if (!uploadId) {
      setPreview(null);
      setFile(null);
      return;
    }

    setCancelling(true);
    setError("");
    setMessage("");

    try {
      const response = await fetch(
        `${API_BASE}/uploads/pending/${uploadId}`,
        {
          method: "DELETE",
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to cancel pending upload."
        );
      }

      setPreview(null);
      setUploadId(null);
      setFile(null);
      setMessage("Pending upload cancelled.");
    } catch (err) {
      setError(err.message || "Cancellation failed.");
    } finally {
      setCancelling(false);
    }
  }

  // --------------------------------------------------
  // RESET
  // --------------------------------------------------

  function resetPage() {
    setFile(null);
    setPreview(null);
    setUploadId(null);
    setError("");
    setMessage("");
  }

  // --------------------------------------------------
  // RENDER
  // --------------------------------------------------

  return (
    <div className="uploads-page">

      <div className="uploads-header">
        <div>
          <h1>Daily Uploads</h1>
          <p>
            Upload sales reports and purchase invoices to update your
            store records.
          </p>
        </div>
      </div>

      {message && (
        <div className="upload-message success">
          <CheckCircle size={18} />
          <span>{message}</span>
        </div>
      )}

      {error && (
        <div className="upload-message error">
          <XCircle size={18} />
          <span>{error}</span>
        </div>
      )}

      {!preview && (
        <div className="upload-card">

          <div className="upload-card-heading">
            <FileText size={22} />
            <div>
              <h2>Upload Document</h2>
              <p>Select the document type and upload a PDF.</p>
            </div>
          </div>

          <div className="upload-form-group">
            <label>Document Type</label>

            <select
              value={documentType}
              onChange={(e) => setDocumentType(e.target.value)}
              disabled={loading}
            >
              <option value="purchase">Purchase Invoice</option>
              <option value="sales">Sales Report</option>
            </select>
          </div>

          <div className="upload-dropzone">
            <Upload size={35} />

            <h3>Select PDF Document</h3>

            <p>PDF files only · Maximum size 10 MB</p>

            <input
              type="file"
              accept=".pdf,application/pdf"
              onChange={handleFileChange}
              disabled={loading}
            />

            {file && (
              <div className="selected-file">
                <FileText size={17} />
                <span>{file.name}</span>
                <span>
                  {(file.size / (1024 * 1024)).toFixed(2)} MB
                </span>
              </div>
            )}
          </div>

          <button
            className="upload-primary-btn"
            onClick={uploadPDF}
            disabled={!file || loading}
          >
            {loading ? (
              <>
                <RefreshCw size={17} className="spin" />
                Processing PDF...
              </>
            ) : (
              <>
                <Upload size={17} />
                Upload and Extract
              </>
            )}
          </button>
        </div>
      )}

      {preview && (
        <div className="upload-preview-card">

          <div className="preview-heading">
            <div>
              <h2>Document Preview</h2>
              <p>
                Verify the extracted information before confirming.
              </p>
            </div>

            <span className="preview-status">
              Pending Review
            </span>
          </div>

          {preview.warnings?.length > 0 && (
            <div className="upload-warning">
              <strong>Extraction warnings</strong>
              <ul>
                {preview.warnings.map((warning, index) => (
                  <li key={index}>{warning}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="preview-form-grid">

            <div className="upload-form-group">
              <label>Document Type</label>
              <select
                value={preview.document_type}
                onChange={(e) =>
                  updatePreview("document_type", e.target.value)
                }
              >
                <option value="purchase">Purchase Invoice</option>
                <option value="sales">Sales Report</option>
              </select>
            </div>

            <div className="upload-form-group">
              <label>Document Number</label>
              <input
                type="text"
                value={preview.document_number || ""}
                onChange={(e) =>
                  updatePreview("document_number", e.target.value)
                }
                placeholder="Enter document number"
              />
            </div>

            <div className="upload-form-group">
              <label>Document Date</label>
              <input
                type="date"
                value={preview.document_date || ""}
                onChange={(e) =>
                  updatePreview("document_date", e.target.value)
                }
              />
            </div>

            {preview.document_type === "purchase" && (
              <div className="upload-form-group">
                <label>Supplier Name</label>
                <input
                  type="text"
                  value={preview.supplier_name || ""}
                  onChange={(e) =>
                    updatePreview("supplier_name", e.target.value)
                  }
                  placeholder="Enter supplier name"
                />
              </div>
            )}

            <div className="upload-form-group">
              <label>Document Total (₹)</label>
              <input
                type="number"
                min="0"
                step="0.01"
                value={preview.total_amount}
                onChange={(e) =>
                  updatePreview("total_amount", e.target.value)
                }
              />
            </div>

          </div>

          <div className="preview-items-heading">
            <div>
              <h3>Extracted Products</h3>
              <p>Review product names, quantities and prices.</p>
            </div>

            <button
              className="upload-add-btn"
              onClick={addItem}
              type="button"
            >
              <Plus size={16} />
              Add Product
            </button>
          </div>

          <div className="preview-table-wrapper">
            <table className="preview-table">
              <thead>
                <tr>
                  <th>Product Name</th>
                  <th>Quantity</th>
                  <th>Unit Price (₹)</th>
                  <th>Discount (₹)</th>
                  <th>Line Total (₹)</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {preview.items.map((item, index) => (
                  <tr key={index}>
                    <td>
                      <input
                        type="text"
                        value={item.product_name}
                        onChange={(e) =>
                          updateItem(
                            index,
                            "product_name",
                            e.target.value
                          )
                        }
                      />
                    </td>

                    <td>
                      <input
                        type="number"
                        min="1"
                        step="1"
                        value={item.quantity}
                        onChange={(e) =>
                          updateItem(
                            index,
                            "quantity",
                            e.target.value
                          )
                        }
                      />
                    </td>

                    <td>
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={item.unit_price}
                        onChange={(e) =>
                          updateItem(
                            index,
                            "unit_price",
                            e.target.value
                          )
                        }
                      />
                    </td>

                    <td>
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={item.discount ?? "0.00"}
                        onChange={(e) =>
                          updateItem(
                            index,
                            "discount",
                            e.target.value
                          )
                        }
                      />
                    </td>

                    <td>
                      <input
                        type="number"
                        min="0"
                        step="0.01"
                        value={item.line_total}
                        onChange={(e) =>
                          updateItem(
                            index,
                            "line_total",
                            e.target.value
                          )
                        }
                      />
                    </td>

                    <td>
                      <button
                        className="upload-delete-btn"
                        onClick={() => removeItem(index)}
                        type="button"
                        title="Remove product"
                      >
                        <Trash2 size={17} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="preview-actions">
            <button
              className="upload-secondary-btn"
              onClick={cancelUpload}
              disabled={confirming || cancelling}
              type="button"
            >
              {cancelling ? "Cancelling..." : "Cancel Upload"}
            </button>

            <button
              className="upload-primary-btn"
              onClick={confirmUpload}
              disabled={confirming || cancelling}
              type="button"
            >
              {confirming ? (
                <>
                  <RefreshCw size={17} className="spin" />
                  Saving...
                </>
              ) : (
                <>
                  <CheckCircle size={17} />
                  Confirm and Update Inventory
                </>
              )}
            </button>
          </div>

        </div>
      )}

      {!preview && !loading && (
        <button
          className="upload-reset-btn"
          onClick={resetPage}
          type="button"
        >
          Reset
        </button>
      )}

    </div>
  );
}

export default DailyUploadsPage;
