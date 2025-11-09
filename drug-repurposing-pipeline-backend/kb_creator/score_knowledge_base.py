#!/usr/bin/env python3

import json
import argparse
import logging
import os
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import List, Dict
from dotenv import load_dotenv
from datetime import datetime
import sys

# Import from local config
from config import Config

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class EntityScore(BaseModel):
    entity: str = Field(description="The name of the entity")
    score: float = Field(description="Importance score from 0 to 1")
    explanation: str = Field(description="Brief explanation of the score")

class EntityScores(BaseModel):
    scores: List[EntityScore] = Field(description="List of scored entities")

def initialize_k2think_llm():
    """Initialize K2 Think API LLM"""
    try:
        return OpenAI(
            api_key=Config.K2_THINK_API_KEY,
            base_url=Config.K2_THINK_BASE_URL
        )
    except Exception as e:
        logger.error(f"Error initializing K2 Think LLM: {str(e)}")
        raise

def create_scoring_prompt(disease_name: str, entity_type: str, entities: List[str]) -> str:
    """Create a prompt for scoring entities"""
    return f"""
    You are an expert in disease biology and molecular mechanisms. Your task is to score the importance of {entity_type} in relation to {disease_name}.
    
    For each {entity_type} listed below, provide:
    1. A score from 0 to 1 indicating its importance in {disease_name} (where 1 is extremely important)
    2. A brief explanation of why you assigned that score
    
    Consider factors such as:
    - Direct involvement in disease mechanisms
    - Frequency of occurrence in disease-related pathways
    - Evidence strength from literature
    - Potential as therapeutic targets
    - Impact on disease progression
    
    {entity_type} to score:
    {', '.join(entities)}
    
    Provide your response in JSON format with the following structure:
    {{
        "scores": [
            {{
                "entity": "entity_name",
                "score": score_value,
                "explanation": "brief explanation"
            }},
            ...
        ]
    }}
    """

def score_entities(llm, disease_name: str, entity_type: str, entities: List[str]) -> List[EntityScore]:
    """Score a list of entities using K2 Think API"""
    if not entities:
        return []
        
    try:
        # Convert dictionary to list for scoring
        entity_list = list(entities.keys()) if isinstance(entities, dict) else entities
        
        # Create batches of 20 entities to avoid context window limits
        batch_size = 20
        batched_entities = [entity_list[i:i + batch_size] for i in range(0, len(entity_list), batch_size)]
        
        all_scores = []
        
        for batch in batched_entities:
            prompt = create_scoring_prompt(disease_name, entity_type, batch)
            
            # Use K2 Think API
            response = llm.chat.completions.create(
                model=Config.LLM_MINI_MODEL,
                messages=[
                    {"role": "system", "content": "You are an expert in disease biology and molecular mechanisms. Provide accurate scores based on scientific evidence."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0
            )
            
            try:
                # Parse the response
                content = response.choices[0].message.content
                # Clean the response if needed
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0].strip()
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0].strip()
                
                parsed_data = json.loads(content)
                batch_scores = []
                
                for score_data in parsed_data.get("scores", []):
                    batch_scores.append(EntityScore(
                        entity=score_data["entity"],
                        score=score_data["score"],
                        explanation=score_data["explanation"]
                    ))
                
                all_scores.extend(batch_scores)
                
            except Exception as e:
                logger.error(f"Error parsing response for {entity_type} batch: {str(e)}")
                # Attempt to continue with other batches
                continue
                
        return all_scores
    
    except Exception as e:
        logger.error(f"Error scoring {entity_type}: {str(e)}")
        return []

def score_entity_type(client, disease_name, entity_type, entities, config=None):
    """
    Score a list of entities using K2 Think API and return as a dictionary
    
    Args:
        client: K2 Think API client
        disease_name: Name of the disease
        entity_type: Type of entity (biological process, molecular function, etc.)
        entities: List of entity names to score
        config: Configuration object (optional)
        
    Returns:
        Dict: Dictionary mapping entity names to scores
    """
    if not entities:
        return {}
    
    try:
        # Get entity scores using the scoring function
        entity_scores = score_entities(
            client, 
            disease_name, 
            entity_type, 
            entities
        )
        
        # Convert to dictionary
        scores_dict = {}
        for score in entity_scores:
            scores_dict[score.entity] = score.score
            
        # Log scoring results
        logger.info(f"Scored {len(scores_dict)}/{len(entities)} {entity_type} entities")
        
        return scores_dict
    
    except Exception as e:
        logger.error(f"Error scoring {entity_type} entities: {str(e)}")
        return {}

def score_knowledge_base(input_file: str, output_file: str = None, client=None, config=None):
    """
    Score a disease knowledge base using K2 Think API to determine entity relevance.
    
    Args:
        input_file: Path to the input knowledge base JSON file
        output_file: Path to the output scored knowledge base JSON file (optional)
        client: K2 Think API client (optional)
        config: Configuration object (optional)
        
    Returns:
        Dict: Scored knowledge base
    """
    try:
        # Get formatted start time
        start_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Log start message
        logger.info(f"Scoring knowledge base: {input_file} (started at {start_time})")
        
        # Load the knowledge base
        try:
            with open(input_file, 'r') as f:
                kb = json.load(f)
        except Exception as e:
            logger.error(f"Error loading knowledge base: {str(e)}")
            return None
        
        # Initialize the scoring client
        client = client or initialize_k2think_llm()
        
        if not client:
            logger.error("Failed to initialize K2 Think API client")
            return None
        
        # Initialize the config
        config = config or Config
        
        # Start the scoring process
        disease_name = kb.get("disease", "Unknown disease")
        logger.info(f"Scoring knowledge base for {disease_name}")
        
        # Ensure we have the required entity types
        required_entities = ["genes", "biological_processes", "molecular_functions", "cellular_components"]
        for entity_type in required_entities:
            if entity_type not in kb:
                logger.warning(f"Knowledge base is missing entity type: {entity_type}")
                kb[entity_type] = {}  # Add empty dict for missing entity type
        
        # Create scored knowledge base structure
        scored_kb = {
            "disease": disease_name,
            "genes": kb["genes"].copy(),  # Gene scores are already from OpenTargets
            "biological_processes": {},
            "molecular_functions": {},
            "cellular_components": {},
            "scoring_timestamp": start_time,
            "scoring_method": "k2think_api"
        }
        
        # Preserve any special fields from original KB
        # Especially the original_query if it exists
        special_fields = ['original_query', 'synonyms', 'efo_id']
        for field in special_fields:
            if field in kb:
                scored_kb[field] = kb[field]
        
        # Score biological processes
        logger.info(f"Scoring {len(kb['biological_processes'])} biological processes")
        scored_kb["biological_processes"] = score_entity_type(
            client, 
            disease_name, 
            "biological process", 
            list(kb["biological_processes"].keys()),
            config
        )
        
        # Score molecular functions
        logger.info(f"Scoring {len(kb['molecular_functions'])} molecular functions")
        scored_kb["molecular_functions"] = score_entity_type(
            client, 
            disease_name, 
            "molecular function", 
            list(kb["molecular_functions"].keys()),
            config
        )
        
        # Score cellular components
        logger.info(f"Scoring {len(kb['cellular_components'])} cellular components")
        scored_kb["cellular_components"] = score_entity_type(
            client, 
            disease_name, 
            "cellular component", 
            list(kb["cellular_components"].keys()),
            config
        )
        
        # Check for failed scoring (empty scores)
        failed_entity_types = []
        for entity_type in ["biological_processes", "molecular_functions", "cellular_components"]:
            if not scored_kb[entity_type] and kb[entity_type]:
                failed_entity_types.append(entity_type)
        
        if failed_entity_types:
            logger.warning(f"Failed to score the following entity types: {', '.join(failed_entity_types)}")
        
        # Save scored knowledge base to file
        if output_file is None:
            # Default output location: same directory as input file, with _scored suffix
            output_file = input_file.replace(".json", "_scored.json")
        
        # Create directory if needed
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        # Write output file
        with open(output_file, 'w') as f:
            json.dump(scored_kb, f, indent=2)
        
        end_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        duration = (datetime.now() - datetime.strptime(start_time, "%Y-%m-%d %H:%M:%S")).total_seconds()
        logger.info(f"Knowledge base scoring completed at {end_time} (duration: {duration:.2f} seconds)")
        logger.info(f"Scored knowledge base saved to {output_file}")
        
        return scored_kb
        
    except Exception as e:
        logger.error(f"Error scoring knowledge base: {str(e)}")
        return None

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    parser = argparse.ArgumentParser(description='Score entities in a knowledge base')
    parser.add_argument('--input', '-i', type=str, required=True, help='Path to knowledge base JSON file')
    parser.add_argument('--output', '-o', type=str, help='Path to save the scored knowledge base')
    args = parser.parse_args()
    
    score_knowledge_base(args.input, args.output) 