export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: "14.18"
  }
  public: {
    Tables: {
      follow_up_tasks: {
        Row: {
          id: string; clinic_id: string; review_id: string; finding_key: string;
          title: string; description: string; source_reference: string;
          status: "open" | "in_progress" | "resolved" | "dismissed";
          assigned_to: string | null; revision: number; closure_verified: boolean;
          created_by: string; created_at: string; updated_at: string;
        };
        Insert: never; Update: never; Relationships: [];
      };
      follow_up_task_events: {
        Row: {
          id: string; task_id: string; clinic_id: string; actor: string; revision: number;
          event_type: "created" | "updated";
          previous_status: "open" | "in_progress" | "resolved" | "dismissed" | null;
          status: "open" | "in_progress" | "resolved" | "dismissed";
          assigned_to: string | null; note: string; evidence_reference: string; created_at: string;
        };
        Insert: never; Update: never; Relationships: [];
      };
      financial_imports: {
        Row: {
          id: string;
          clinic_id: string;
          kind: string;
          filename: string;
          source_sha256: string;
          normalized_sha256: string | null;
          source_text: string;
          normalized_payload: Json | null;
          status: string;
          row_count: number;
          diagnostics: Json;
          created_by: string;
          created_at: string;
          decided_at: string | null;
        };
        Insert: never;
        Update: never;
        Relationships: [];
      };
      financial_records: {
        Row: {
          clinic_id: string;
          kind: string;
          record_key: string;
          payload: Json;
          import_id: string;
          created_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [];
      };
      financial_reviews: {
        Row: {
          id: string;
          clinic_id: string;
          snapshot: Json;
          engine_version: string;
          engine_manifest_sha256: string;
          input_sha256: string;
          source_import_ids: string[];
          externally_verified: boolean;
          created_by: string;
          created_at: string;
        };
        Insert: never;
        Update: never;
        Relationships: [];
      };


      audit_events: {
        Row: {
          action: string
          actor: string
          clinic_id: string | null
          created_at: string
          detail: Json
          id: number
        }
        Insert: {
          action: string
          actor: string
          clinic_id?: string | null
          created_at?: string
          detail?: Json
          id?: never
        }
        Update: {
          action?: string
          actor?: string
          clinic_id?: string | null
          created_at?: string
          detail?: Json
          id?: never
        }
        Relationships: [
          {
            foreignKeyName: "audit_events_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
        ]
      }
      cases: {
        Row: {
          case_id: string
          clinic_id: string
          created_at: string
          hcpcs: string
          import_id: string
          ndc: string
          package_units: number
          payer_allowed_per_unit: number
          service_date: string
          units_per_administration: number
        }
        Insert: {
          case_id: string
          clinic_id: string
          created_at?: string
          hcpcs: string
          import_id: string
          ndc: string
          package_units: number
          payer_allowed_per_unit: number
          service_date: string
          units_per_administration: number
        }
        Update: {
          case_id?: string
          clinic_id?: string
          created_at?: string
          hcpcs?: string
          import_id?: string
          ndc?: string
          package_units?: number
          payer_allowed_per_unit?: number
          service_date?: string
          units_per_administration?: number
        }
        Relationships: [
          {
            foreignKeyName: "cases_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "cases_import_id_fkey"
            columns: ["import_id"]
            isOneToOne: false
            referencedRelation: "imports"
            referencedColumns: ["id"]
          },
        ]
      }
      clinic_members: {
        Row: {
          clinic_id: string
          created_at: string
          role: string
          user_id: string
        }
        Insert: {
          clinic_id: string
          created_at?: string
          role?: string
          user_id: string
        }
        Update: {
          clinic_id?: string
          created_at?: string
          role?: string
          user_id?: string
        }
        Relationships: [
          {
            foreignKeyName: "clinic_members_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
        ]
      }
      clinics: {
        Row: {
          created_at: string
          created_by: string
          id: string
          name: string
          state_code: string | null
        }
        Insert: {
          created_at?: string
          created_by: string
          id?: string
          name: string
          state_code?: string | null
        }
        Update: {
          created_at?: string
          created_by?: string
          id?: string
          name?: string
          state_code?: string | null
        }
        Relationships: []
      }
      financial_documents: {
        Row: {
          clinic_id: string
          created_at: string
          doc_ref: string
          id: string
          import_id: string
          kind: string
          payload: Json
        }
        Insert: {
          clinic_id: string
          created_at?: string
          doc_ref: string
          id?: string
          import_id: string
          kind: string
          payload: Json
        }
        Update: {
          clinic_id?: string
          created_at?: string
          doc_ref?: string
          id?: string
          import_id?: string
          kind?: string
          payload?: Json
        }
        Relationships: [
          {
            foreignKeyName: "financial_documents_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "financial_documents_import_id_fkey"
            columns: ["import_id"]
            isOneToOne: false
            referencedRelation: "imports"
            referencedColumns: ["id"]
          },
        ]
      }
      imports: {
        Row: {
          byte_size: number
          clinic_id: string
          created_at: string
          created_by: string
          decided_at: string | null
          errors: Json
          filename: string
          id: string
          kind: string
          row_count: number
          source_sha256: string
          status: string
        }
        Insert: {
          byte_size: number
          clinic_id: string
          created_at?: string
          created_by: string
          decided_at?: string | null
          errors?: Json
          filename: string
          id?: string
          kind: string
          row_count?: number
          source_sha256: string
          status: string
        }
        Update: {
          byte_size?: number
          clinic_id?: string
          created_at?: string
          created_by?: string
          decided_at?: string | null
          errors?: Json
          filename?: string
          id?: string
          kind?: string
          row_count?: number
          source_sha256?: string
          status?: string
        }
        Relationships: [
          {
            foreignKeyName: "imports_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
        ]
      }
      profiles: {
        Row: {
          created_at: string
          display_name: string
          id: string
          updated_at: string
        }
        Insert: {
          created_at?: string
          display_name?: string
          id: string
          updated_at?: string
        }
        Update: {
          created_at?: string
          display_name?: string
          id?: string
          updated_at?: string
        }
        Relationships: []
      }
      quotes: {
        Row: {
          case_id: string
          clinic_id: string
          created_at: string
          import_id: string
          ndc: string
          package_price: number
          package_units: number
          quote_date: string
          quote_id: string
          supplier: string
          valid_until: string
        }
        Insert: {
          case_id: string
          clinic_id: string
          created_at?: string
          import_id: string
          ndc: string
          package_price: number
          package_units: number
          quote_date: string
          quote_id: string
          supplier: string
          valid_until: string
        }
        Update: {
          case_id?: string
          clinic_id?: string
          created_at?: string
          import_id?: string
          ndc?: string
          package_price?: number
          package_units?: number
          quote_date?: string
          quote_id?: string
          supplier?: string
          valid_until?: string
        }
        Relationships: [
          {
            foreignKeyName: "quotes_clinic_id_case_id_fkey"
            columns: ["clinic_id", "case_id"]
            isOneToOne: false
            referencedRelation: "cases"
            referencedColumns: ["clinic_id", "case_id"]
          },
          {
            foreignKeyName: "quotes_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "quotes_import_id_fkey"
            columns: ["import_id"]
            isOneToOne: false
            referencedRelation: "imports"
            referencedColumns: ["id"]
          },
        ]
      }
      staged_rows: {
        Row: {
          clinic_id: string
          import_id: string
          payload: Json
          row_no: number
        }
        Insert: {
          clinic_id: string
          import_id: string
          payload: Json
          row_no: number
        }
        Update: {
          clinic_id?: string
          import_id?: string
          payload?: Json
          row_no?: number
        }
        Relationships: [
          {
            foreignKeyName: "staged_rows_clinic_id_fkey"
            columns: ["clinic_id"]
            isOneToOne: false
            referencedRelation: "clinics"
            referencedColumns: ["id"]
          },
          {
            foreignKeyName: "staged_rows_import_id_fkey"
            columns: ["import_id"]
            isOneToOne: false
            referencedRelation: "imports"
            referencedColumns: ["id"]
          },
        ]
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      create_follow_up_task: {
        Args: { p_clinic: string; p_review: string; p_finding_key: string; p_title: string; p_description: string; p_source_reference: string; p_assigned_to?: string | null };
        Returns: Json;
      };
      update_follow_up_task: {
        Args: { p_task: string; p_expected_revision: number; p_status: string; p_assigned_to: string | null; p_note: string; p_evidence_reference: string };
        Returns: Json;
      };
      list_clinic_task_members: {
        Args: { p_clinic: string };
        Returns: { user_id: string; display_label: string; role: string }[];
      };

      stage_financial_import: {
        Args: { p_clinic: string; p_kind: string; p_filename: string; p_content: string };
        Returns: Json;
      };
      commit_financial_import: { Args: { p_import: string }; Returns: Json };
      save_financial_review: {
        Args: {
          p_clinic: string;
          p_snapshot: Json;
          p_engine_version: string;
          p_engine_manifest_sha256: string;
          p_input_sha256: string;
          p_source_import_ids: string[];
        };
        Returns: string;
      };


      can_read_source: { Args: { _name: string }; Returns: boolean }
      can_upload_source: { Args: { _name: string }; Returns: boolean }
      commit_import: { Args: { p_import: string }; Returns: Json }
      create_clinic: {
        Args: { p_name: string; p_state_code?: string }
        Returns: string
      }
      discard_import: { Args: { p_import: string }; Returns: undefined }
      dt_audit: {
        Args: { _action: string; _clinic: string; _detail: Json }
        Returns: undefined
      }
      dt_field_error: {
        Args: { _field: string; _val: string }
        Returns: string
      }
      dt_kind_fields: { Args: { _kind: string }; Returns: string[] }
      dt_object_errors: {
        Args: { _kind: string; _label: string; _obj: Json }
        Returns: string[]
      }
      is_clinic_member: { Args: { _clinic: string }; Returns: boolean }
      stage_import: {
        Args: {
          p_clinic: string
          p_content: string
          p_filename: string
          p_kind: string
        }
        Returns: Json
      }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, "__InternalSupabase">

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, "public">]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema["Tables"] & DefaultSchema["Views"])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Views"])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema["Tables"] &
        DefaultSchema["Views"])
    ? (DefaultSchema["Tables"] &
        DefaultSchema["Views"])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema["Tables"]
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends (DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"]
    : never) = never,
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions["schema"]]["Tables"][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema["Tables"]
    ? DefaultSchema["Tables"][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema["Enums"]
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends (DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"]
    : never) = never,
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions["schema"]]["Enums"][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema["Enums"]
    ? DefaultSchema["Enums"][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema["CompositeTypes"]
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends (PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"]
    : never) = never,
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions["schema"]]["CompositeTypes"][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema["CompositeTypes"]
    ? DefaultSchema["CompositeTypes"][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {},
  },
} as const

