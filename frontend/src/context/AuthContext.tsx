import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { TOKEN_STORAGE_KEY } from "../services/api";
import {
  fetchCurrentUser,
  loginAccount,
  registerAccount,
} from "../services/authService";
import { fetchMyBusiness } from "../services/businessService";
import type {
  AuthResponse,
  BusinessProfile,
  LoginPayload,
  RegisterPayload,
  UserProfile,
} from "../types";

export interface AuthContextValue {
  user: UserProfile | null;
  business: BusinessProfile | null;
  loading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<AuthResponse>;
  register: (payload: RegisterPayload) => Promise<AuthResponse>;
  logout: () => void;
  refreshBusiness: () => Promise<BusinessProfile | null>;
  setBusiness: (business: BusinessProfile | null) => void;
}

export const AuthContext = createContext<AuthContextValue | undefined>(
  undefined
);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [business, setBusiness] = useState<BusinessProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadSession = useCallback(async () => {
    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!token) {
      setUser(null);
      setBusiness(null);
      setLoading(false);
      return;
    }

    try {
      const currentUser = await fetchCurrentUser();
      setUser(currentUser);
      try {
        const myBusiness = await fetchMyBusiness();
        setBusiness(myBusiness);
      } catch {
        setBusiness(null);
      }
    } catch {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      setUser(null);
      setBusiness(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSession();
  }, [loadSession]);

  const login = useCallback(async (payload: LoginPayload) => {
    const res = await loginAccount(payload);
    if (res.access_token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      setUser(res.user);
      try {
        const myBusiness = await fetchMyBusiness();
        setBusiness(myBusiness);
      } catch {
        setBusiness(null);
      }
    }
    return res;
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const res = await registerAccount(payload);
    if (res.access_token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      setUser(res.user);
      setBusiness(null);
    }
    return res;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setUser(null);
    setBusiness(null);
  }, []);

  const refreshBusiness = useCallback(async () => {
    const myBusiness = await fetchMyBusiness();
    setBusiness(myBusiness);
    return myBusiness;
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      business,
      loading,
      isAuthenticated: Boolean(user),
      login,
      register,
      logout,
      refreshBusiness,
      setBusiness,
    }),
    [user, business, loading, login, register, logout, refreshBusiness]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

