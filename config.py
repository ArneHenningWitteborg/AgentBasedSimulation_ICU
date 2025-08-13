"""
Configuration module for ICU bed allocation simulation.
Configure parameters for the simulation in SimulationConfig-Class.
"""

from dataclasses import dataclass
from typing import List, Dict, Any
from enum import Enum


class ICUPolicy(Enum):
    """Available ICU allocation policies."""
    URGENCY = "urgency"
    FCFS = "first_come_first_served"
    SHORTEST_STAY = "shortest_stay_first"
    QUOTA_BASED = "quota_based"


class DepartmentPolicy(Enum):
    """Available department request policies."""
    STRICT_SCHEDULE = "strict_schedule"
    PERSISTENT = "persistent"
    URGENCY_PUSH = "urgency_push"
    FLEXIBLE = "flexible"


@dataclass
class SimulationConfig:
    """Main simulation configuration parameters."""
    
    # Simulation timeline
    simulation_days: int = 30
    start_date: str = "2024-01-01"
    
    # ICU capacity
    total_icu_beds: int = 20
    emergency_reserve_beds: int = 2  # Reserved for emergency cases
    
    # Dataset configuration
    dataset_size: str = "medium"  # "small", "medium", "large"
    dataset_sizes: Dict[str, int] = None
    
    # Agent policies
    icu_policy: ICUPolicy = ICUPolicy.URGENCY
    default_department_policy: DepartmentPolicy = DepartmentPolicy.STRICT_SCHEDULE
    
    # Department-specific policies (can override default)
    department_policies: Dict[str, DepartmentPolicy] = None
    
    # Department quotas (for quota-based ICU policy)
    department_quotas: Dict[str, float] = None
    
    # Random seed for reproducibility
    random_seed: int = 42
    
    # Output configuration
    output_directory: str = "results"
    save_daily_snapshots: bool = True
    save_patient_outcomes: bool = True
    
    def __post_init__(self):
        """Initialize default values for complex attributes."""
        if self.dataset_sizes is None:
            self.dataset_sizes = {
                "small": 20,
                "medium": 100,
                "large": 500,
                "extra_large": 1000
            }
        
        if self.department_policies is None:
            self.department_policies = {
                "cardiology": DepartmentPolicy.URGENCY_PUSH,
                "surgery": DepartmentPolicy.STRICT_SCHEDULE,
                "neurology": DepartmentPolicy.PERSISTENT,
                "oncology": DepartmentPolicy.FLEXIBLE,
                "orthopedics": DepartmentPolicy.STRICT_SCHEDULE
            }
        
        if self.department_quotas is None:
            self.department_quotas = {
                "cardiology": 0.25,
                "surgery": 0.30,
                "neurology": 0.20,
                "oncology": 0.15,
                "orthopedics": 0.10
            }


@dataclass
class PatientConfig:
    """Configuration for patient data generation."""
    
    # Urgency levels (1 = highest, 5 = lowest)
    urgency_levels: List[int] = None
    urgency_weights: List[float] = None
    
    # Severity scores (0-100, higher = more severe)
    severity_min: int = 10
    severity_max: int = 95
    
    # Length of stay (days)
    los_min: int = 1
    los_max: int = 14
    los_mean: float = 4.5
    los_std: float = 2.0
    
    # Departments and their weights
    departments: List[str] = None
    department_weights: List[float] = None
    
    # Procedure types per department
    procedure_types: Dict[str, List[str]] = None
    
    # Patient demographics
    age_min: int = 18
    age_max: int = 90
    age_mean: float = 65
    age_std: float = 15
    
    def __post_init__(self):
        """Initialize default values."""
        if self.urgency_levels is None:
            self.urgency_levels = [1, 2, 3, 4, 5]
        
        if self.urgency_weights is None:
            # Higher urgency (lower numbers) are less common
            self.urgency_weights = [0.1, 0.2, 0.4, 0.2, 0.1]
        
        if self.departments is None:
            self.departments = ["cardiology", "surgery", "neurology", "oncology", "orthopedics"]
        
        if self.department_weights is None:
            self.department_weights = [0.25, 0.30, 0.20, 0.15, 0.10]
        
        if self.procedure_types is None:
            self.procedure_types = {
                "cardiology": ["cardiac_surgery", "catheterization", "valve_repair", "bypass"],
                "surgery": ["general_surgery", "vascular", "transplant", "trauma"],
                "neurology": ["craniotomy", "spine_surgery", "tumor_removal", "aneurysm"],
                "oncology": ["tumor_resection", "chemotherapy_monitoring", "bone_marrow"],
                "orthopedics": ["joint_replacement", "spine_fusion", "trauma_repair"]
            }


@dataclass
class AnalysisConfig:
    """Configuration for analysis and visualization."""
    
    # Metrics to calculate
    calculate_utilization: bool = True
    calculate_waiting_times: bool = True
    calculate_fairness_metrics: bool = True
    calculate_department_metrics: bool = True
    
    # Visualization settings
    create_plots: bool = True
    plot_format: str = "png"  # "png", "svg", "pdf"
    plot_dpi: int = 300
    
    # Fairness metrics
    fairness_metrics: List[str] = None
    
    def __post_init__(self):
        """Initialize default fairness metrics."""
        if self.fairness_metrics is None:
            self.fairness_metrics = [
                "gini_coefficient",
                "department_balance",
                "urgency_priority_score",
                "waiting_time_variance"
            ]


# Default configuration instances
DEFAULT_SIMULATION_CONFIG = SimulationConfig()
DEFAULT_PATIENT_CONFIG = PatientConfig()
DEFAULT_ANALYSIS_CONFIG = AnalysisConfig()


def load_config_from_file(config_path: str) -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to YAML configuration file
        
    Returns:
        Dictionary with configuration parameters
    """
    import yaml
    
    try:
        with open(config_path, 'r') as file:
            return yaml.safe_load(file)
    except FileNotFoundError:
        print(f"Configuration file {config_path} not found. Using default configuration.")
        return {}
    except yaml.YAMLError as e:
        print(f"Error parsing configuration file: {e}")
        return {}


def create_scenario_configs(base_config: SimulationConfig, 
                          policy_combinations: List[Dict[str, Any]]) -> List[SimulationConfig]:
    """
    Create multiple configuration scenarios for systematic analysis.
    
    Args:
        base_config: Base configuration to modify
        policy_combinations: List of parameter modifications
        
    Returns:
        List of configuration objects for different scenarios
    """
    scenarios = []
    
    for i, modifications in enumerate(policy_combinations):
        # Create a copy of base config
        scenario_config = SimulationConfig(**base_config.__dict__)
        
        # Apply modifications
        for key, value in modifications.items():
            if hasattr(scenario_config, key):
                setattr(scenario_config, key, value)
        
        scenarios.append(scenario_config)
    
    return scenarios