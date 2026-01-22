package com.healthcare.entity;

import jakarta.persistence.*;
import java.util.List;
import com.healthcare.entity.Household;

@Entity
@Table(name = "users")
public class User {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;
    private Integer age;
    private String bloodType;
    private String birthDate; // ISO date string
    private Double height;
    private Double weight;
    private String allergies;
    private String majorIllnessHistory;

    private String phone;
    private Boolean isOwner = false; // 户主标记
    private String relationToOwner; // 在被建档时记录与户主关系

    @ManyToOne
    @JoinColumn(name = "household_id")
    private Household household;

    // getters / setters
    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Integer getAge() { return age; }
    public void setAge(Integer age) { this.age = age; }
    public String getBloodType() { return bloodType; }
    public void setBloodType(String bloodType) { this.bloodType = bloodType; }
    public String getBirthDate() { return birthDate; }
    public void setBirthDate(String birthDate) { this.birthDate = birthDate; }
    public Double getHeight() { return height; }
    public void setHeight(Double height) { this.height = height; }
    public Double getWeight() { return weight; }
    public void setWeight(Double weight) { this.weight = weight; }
    public String getAllergies() { return allergies; }
    public void setAllergies(String allergies) { this.allergies = allergies; }
    public String getMajorIllnessHistory() { return majorIllnessHistory; }
    public void setMajorIllnessHistory(String majorIllnessHistory) { this.majorIllnessHistory = majorIllnessHistory; }
    public String getPhone() { return phone; }
    public void setPhone(String phone) { this.phone = phone; }
    public Boolean getIsOwner() { return isOwner; }
    public void setIsOwner(Boolean isOwner) { this.isOwner = isOwner; }
    public String getRelationToOwner() { return relationToOwner; }
    public void setRelationToOwner(String relationToOwner) { this.relationToOwner = relationToOwner; }
    public Household getHousehold() { return household; }
    public void setHousehold(Household household) { this.household = household; }
}
