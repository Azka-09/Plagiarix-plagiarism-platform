import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../context/AuthContext";
import { AuthForm } from "../pages/Landing";
import { authApi } from "../services/endpoints";

vi.mock("../services/endpoints", () => ({
  authApi: { login: vi.fn(), register: vi.fn(), me: vi.fn() },
}));

const renderForm = () =>
  render(
    <MemoryRouter>
      <AuthProvider>
        <AuthForm />
      </AuthProvider>
    </MemoryRouter>,
  );

describe("AuthForm", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.mocked(authApi.login).mockReset();
  });

  it("validates required fields before calling the API", async () => {
    renderForm();
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Email is required.")).toBeInTheDocument();
    expect(screen.getByText("Password is required.")).toBeInTheDocument();
    expect(authApi.login).not.toHaveBeenCalled();
  });

  it("enforces password strength on registration", async () => {
    renderForm();
    await userEvent.click(screen.getByRole("tab", { name: "Create account" }));
    await userEvent.type(screen.getByLabelText("Full name"), "Ayesha Khan");
    await userEvent.type(screen.getByLabelText("Email"), "ayesha@uni.edu");
    await userEvent.type(screen.getByLabelText("Password"), "short");
    await userEvent.click(screen.getByRole("button", { name: "Create student account" }));
    expect(await screen.findByText(/8\+ characters/)).toBeInTheDocument();
    expect(authApi.register).not.toHaveBeenCalled();
  });

  it("stores the token after a successful login", async () => {
    vi.mocked(authApi.login).mockResolvedValue({
      access_token: "tok",
      token_type: "bearer",
      user: { id: 1, email: "a@b.co", full_name: "A", role: "student", is_active: true, created_at: "" },
    });
    renderForm();
    await userEvent.type(screen.getByLabelText("Email"), "a@b.co");
    await userEvent.type(screen.getByLabelText("Password"), "Secret123");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(localStorage.getItem("plagiarix.token")).toBe("tok"));
    expect(authApi.login).toHaveBeenCalledWith("a@b.co", "Secret123");
  });

  it("shows the server's error message", async () => {
    vi.mocked(authApi.login).mockRejectedValue(
      Object.assign(new Error("401"), { isAxiosError: true, response: { status: 401, data: { detail: "Invalid email or password." } } }),
    );
    renderForm();
    await userEvent.type(screen.getByLabelText("Email"), "a@b.co");
    await userEvent.type(screen.getByLabelText("Password"), "wrong");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
  });
});
