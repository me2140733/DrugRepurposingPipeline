#!/usr/bin/env python3

import requests
import json
import pandas as pd
from typing import Dict, List, Optional
import time

class OpenTargetsAPI:
    def __init__(self):
        self.base_url = "https://api.platform.opentargets.org/api/v4/graphql"
        self.headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
    
    def get_disease_associations(self, disease_id: str, page_size: int = 100) -> Dict:
        """
        Extract biological entities associated with a disease.
        Note: knownDrugs uses different pagination than associatedTargets.
        """
        
        # Corrected query - knownDrugs uses size parameter, not page object
        query_string = """
        query diseaseQuery($efoId: String!, $pageSize: Int!, $pageIndex: Int!, $drugSize: Int!) {
            disease(efoId: $efoId) {
                id
                name
                description
                therapeuticAreas {
                    id
                    name
                }
                associatedTargets(page: { index: $pageIndex, size: $pageSize }) {
                    count
                    rows {
                        target {
                            id
                            approvedSymbol
                            approvedName
                            biotype
                        }
                        score
                        datatypeScores {
                            id
                            score
                        }
                    }
                }
                knownDrugs(size: $drugSize) {
                    count
                    rows {
                        drug {
                            id
                            name
                            drugType
                            maximumClinicalTrialPhase
                        }
                        phase
                        status
                    }
                }
            }
        }
        """
        
        variables = {
            "efoId": disease_id,
            "pageSize": page_size,
            "pageIndex": 0,
            "drugSize": 1000  # knownDrugs uses simple size parameter
        }
        
        payload = {
            "query": query_string,
            "variables": variables
        }
        
        try:
            print(f"Sending corrected request...")
            
            response = requests.post(
                self.base_url,
                json=payload,
                headers=self.headers,
                timeout=30
            )
            
            print(f"Response status: {response.status_code}")
            
            if response.status_code != 200:
                print(f"Response content: {response.text}")
                response.raise_for_status()
            
            data = response.json()
            
            if 'errors' in data:
                print(f"GraphQL errors: {data['errors']}")
                return None
                
            return data.get('data', {}).get('disease')
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response content: {e.response.text}")
            return None
        except Exception as e:
            print(f"Error processing response: {e}")
            return None

    def get_all_targets_paginated(self, disease_id: str) -> List[Dict]:
        """
        Retrieve all target associations using pagination.
        """
        all_targets = []
        page_index = 0
        page_size = 100
        
        while True:
            query_string = """
            query targetsAssociatedWithDisease($efoId: String!, $pageSize: Int!, $pageIndex: Int!) {
                disease(efoId: $efoId) {
                    associatedTargets(page: { index: $pageIndex, size: $pageSize }) {
                        count
                        rows {
                            target {
                                id
                                approvedSymbol
                                approvedName
                                biotype
                            }
                            score
                            datatypeScores {
                                id
                                score
                            }
                        }
                    }
                }
            }
            """
            
            variables = {
                "efoId": disease_id,
                "pageSize": page_size,
                "pageIndex": page_index
            }
            
            payload = {
                "query": query_string,
                "variables": variables
            }
            
            try:
                response = requests.post(
                    self.base_url,
                    json=payload,
                    headers=self.headers,
                    timeout=30
                )
                response.raise_for_status()
                
                data = response.json()
                if 'errors' in data:
                    print(f"GraphQL errors: {data['errors']}")
                    break
                
                targets_data = data['data']['disease']['associatedTargets']
                current_batch = targets_data['rows']
                all_targets.extend(current_batch)
                
                print(f"Retrieved page {page_index}, got {len(current_batch)} targets")
                
                # Check if we've retrieved all data
                if len(current_batch) < page_size:
                    break
                
                page_index += 1
                time.sleep(0.2)  # Rate limiting
                
            except Exception as e:
                print(f"Error in pagination at page {page_index}: {e}")
                break
        
        return all_targets

def process_disease_data(disease_data: Dict) -> Dict:
    """
    Process and organize the disease association data into structured format.
    """
    if not disease_data:
        return None
    
    # Extract target associations
    targets_df = pd.DataFrame()
    if disease_data.get('associatedTargets', {}).get('rows'):
        target_rows = []
        for row in disease_data['associatedTargets']['rows']:
            target_info = {
                'entity_type': 'target',
                'entity_id': row['target']['id'],
                'symbol': row['target']['approvedSymbol'],
                'name': row['target']['approvedName'],
                'biotype': row['target'].get('biotype', 'Unknown'),
                'overall_score': row['score']
            }
            
            # Add datatype-specific scores
            for dt_score in row.get('datatypeScores', []):
                target_info[f"{dt_score['id']}_score"] = dt_score['score']
            
            target_rows.append(target_info)
        
        targets_df = pd.DataFrame(target_rows)
    
    # Extract drug associations
    drugs_df = pd.DataFrame()
    if disease_data.get('knownDrugs', {}).get('rows'):
        drug_rows = []
        for row in disease_data['knownDrugs']['rows']:
            drug_info = {
                'entity_type': 'drug',
                'entity_id': row['drug']['id'],
                'name': row['drug']['name'],
                'drug_type': row['drug'].get('drugType', 'Unknown'),
                'clinical_phase': row['drug'].get('maximumClinicalTrialPhase', 0),
                'phase': row.get('phase', 0),
                'status': row.get('status', 'Unknown')
            }
            drug_rows.append(drug_info)
        
        drugs_df = pd.DataFrame(drug_rows)
    
    return {
        'disease_info': {
            'id': disease_data['id'],
            'name': disease_data['name'],
            'description': disease_data.get('description', ''),
            'therapeutic_areas': [ta['name'] for ta in disease_data.get('therapeuticAreas', [])]
        },
        'targets': targets_df,
        'drugs': drugs_df,
        'summary': {
            'total_targets': len(targets_df),
            'total_drugs': len(drugs_df),
            'top_targets': targets_df.nlargest(5, 'overall_score')[['symbol', 'name', 'overall_score']].to_dict('records') if not targets_df.empty else []
        }
    }

def main():
    """
    Main function with corrected API calls.
    """
    # Coronary artery disease (as confirmed by your simple query)
    disease_id = "EFO_0001645"
    
    print(f"Fetching associations for coronary artery disease...")
    
    api = OpenTargetsAPI()
    disease_data = api.get_disease_associations(disease_id)
    
    if disease_data:
        processed_data = process_disease_data(disease_data)
        
        if processed_data:
            print(f"\n=== DISEASE INFORMATION ===")
            print(f"Disease: {processed_data['disease_info']['name']}")
            print(f"ID: {processed_data['disease_info']['id']}")
            print(f"Description: {processed_data['disease_info']['description']}")
            print(f"Therapeutic Areas: {', '.join(processed_data['disease_info']['therapeutic_areas'])}")
            
            print(f"\n=== SUMMARY ===")
            print(f"Total associated targets: {processed_data['summary']['total_targets']}")
            print(f"Total known drugs: {processed_data['summary']['total_drugs']}")
            
            if processed_data['summary']['top_targets']:
                print(f"\n=== TOP 5 ASSOCIATED TARGETS ===")
                for i, target in enumerate(processed_data['summary']['top_targets'], 1):
                    print(f"{i}. {target['symbol']} ({target['name']})")
                    print(f"   Association Score: {target['overall_score']:.4f}")
            
            # Show datatype breakdown for top target
            if not processed_data['targets'].empty:
                top_target = processed_data['targets'].iloc[0]
                print(f"\n=== DETAILED SCORES FOR TOP TARGET: {top_target['symbol']} ===")
                score_columns = [col for col in processed_data['targets'].columns if col.endswith('_score')]
                for col in score_columns:
                    if pd.notna(top_target[col]):
                        datatype = col.replace('_score', '')
                        print(f"  {datatype}: {top_target[col]:.4f}")
            
            # Save to files
            if not processed_data['targets'].empty:
                filename = f"{disease_id}_targets.csv"
                processed_data['targets'].to_csv(filename, index=False)
                print(f"\nTarget associations saved to {filename}")
            
            if not processed_data['drugs'].empty:
                filename = f"{disease_id}_drugs.csv"
                processed_data['drugs'].to_csv(filename, index=False)
                print(f"Drug associations saved to {filename}")
                
            # Show drug information
            if not processed_data['drugs'].empty:
                print(f"\n=== KNOWN DRUGS (First 5) ===")
                for i, (_, drug) in enumerate(processed_data['drugs'].head().iterrows(), 1):
                    print(f"{i}. {drug['name']} (Phase {drug['clinical_phase']})")
    
    else:
        print("Failed to retrieve disease data")

if __name__ == "__main__":
    main()
